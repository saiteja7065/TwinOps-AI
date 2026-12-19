"""Database engine, bounded connections and the transaction scope used by every request."""

import time
from collections.abc import Generator, Iterator
from contextlib import contextmanager
from typing import Any
from uuid import UUID

import psycopg
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session, sessionmaker

from app.config import ConnectionSettings
from app.errors import unsafe_database

# Reads the organization this connection arrived with, then sets it for this transaction only.
ENTER_CONTEXT = text("""
    WITH arrived AS MATERIALIZED (SELECT current_setting('app.organization_id', true) AS value)
    SELECT value, set_config('app.organization_id', :organization_id, true) FROM arrived
""")


class BoundedConnection(psycopg.Connection[Any]):
    """A connection that stops waiting when the server goes silent.

    statement_timeout runs inside PostgreSQL, so it cannot help if PostgreSQL itself is frozen.
    Psycopg wakes the generator regularly while waiting, which lets us check a client deadline.
    """

    reply_timeout_s: float = 6.0

    def wait(self, gen: Generator[Any, Any, Any], *args: Any, **kwargs: Any) -> Any:
        return super().wait(self._with_deadline(gen), *args, **kwargs)

    def _with_deadline(self, gen: Generator[Any, Any, Any]) -> Generator[Any, Any, Any]:
        deadline = time.monotonic() + self.reply_timeout_s
        try:
            state = next(gen)
            while True:
                ready = yield state
                if not ready and time.monotonic() > deadline:
                    gen.close()
                    self.close()  # closed connections are discarded by the pool
                    raise psycopg.OperationalError("database did not reply in time")
                state = gen.send(ready)
        except StopIteration as done:
            return done.value


class Database:
    def __init__(
        self, settings: ConnectionSettings, program: str = "twinops-api", read_only: bool = True
    ) -> None:
        def connect() -> BoundedConnection:
            connection = BoundedConnection.connect(
                host=settings.db_host,
                port=settings.db_port,
                dbname=settings.db_name,
                user=settings.db_user,
                password=settings.db_password.get_secret_value(),
                connect_timeout=settings.db_connect_timeout_s,
                application_name=program,
                options=(
                    f"-c statement_timeout={settings.db_statement_timeout_ms}"
                    f" -c lock_timeout={settings.db_lock_timeout_ms}"
                    " -c idle_in_transaction_session_timeout=10000"
                    f" -c default_transaction_read_only={'on' if read_only else 'off'}"
                    " -c timezone=UTC"
                ),
            )
            # One second of grace lets the server's own timeout win when it is responsive.
            connection.reply_timeout_s = settings.db_statement_timeout_ms / 1000 + 1
            return connection

        self.engine = create_engine(
            "postgresql+psycopg://",  # details stay in connect(), never in a printable URL
            creator=connect,
            pool_size=settings.db_pool_size,
            max_overflow=settings.db_max_overflow,
            pool_timeout=settings.db_pool_timeout_s,
            pool_pre_ping=True,
            hide_parameters=True,
        )
        self._sessions = sessionmaker(self.engine, expire_on_commit=False)

    @contextmanager
    def transaction(
        self, organization_id: UUID | None = None, *, snapshot: bool = False
    ) -> Iterator[Session]:
        """Commit on success, roll back on any exception, always return the connection.

        A connection that already names an organization is unsafe: a stored default or an
        earlier session-wide setting chose it, not this server. It is discarded, never used.

        With snapshot, every query sees the database as it was at the first one.
        """
        with self._sessions.begin() as session:
            if snapshot:
                session.connection(execution_options={"isolation_level": "REPEATABLE READ"})
            context = {"organization_id": str(organization_id or "")}
            if session.scalar(ENTER_CONTEXT, context):
                session.connection().invalidate()
                raise unsafe_database()
            yield session

    @contextmanager
    def tenant_transaction(self, organization_id: UUID) -> Iterator[Session]:
        """A transaction in which row-level security shows one organization only.

        The final True makes the setting local to this transaction. PostgreSQL forgets it on
        commit and on rollback, so the next user of this pooled connection starts with none.
        One snapshot keeps the parts of a response, such as a page and its total, consistent.
        """
        with self.transaction(organization_id, snapshot=True) as session:
            yield session

    def dispose(self) -> None:
        self.engine.dispose()
