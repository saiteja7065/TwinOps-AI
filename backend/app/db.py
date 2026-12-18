"""Database engine, bounded connections and the transaction scope used by every request."""

import time
from collections.abc import Generator, Iterator
from contextlib import contextmanager
from typing import Any
from uuid import UUID

import psycopg
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session, sessionmaker

from app.config import Settings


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
    def __init__(self, settings: Settings) -> None:
        def connect() -> BoundedConnection:
            connection = BoundedConnection.connect(
                host=settings.db_host,
                port=settings.db_port,
                dbname=settings.db_name,
                user=settings.db_user,
                password=settings.db_password.get_secret_value(),
                connect_timeout=settings.db_connect_timeout_s,
                application_name="twinops-api",
                options=(
                    f"-c statement_timeout={settings.db_statement_timeout_ms}"
                    f" -c lock_timeout={settings.db_lock_timeout_ms}"
                    " -c idle_in_transaction_session_timeout=10000"
                    " -c default_transaction_read_only=on"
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
    def transaction(self) -> Iterator[Session]:
        """Commit on success, roll back on any exception, always return the connection."""
        with self._sessions.begin() as session:
            yield session

    @contextmanager
    def tenant_transaction(self, organization_id: UUID) -> Iterator[Session]:
        """A transaction in which row-level security shows one organization only.

        The final True makes the setting local to this transaction. PostgreSQL forgets it on
        commit and on rollback, so the next user of this pooled connection starts with none.
        """
        with self.transaction() as session:
            context = func.set_config("app.organization_id", str(organization_id), True)
            session.execute(select(context))
            yield session

    def dispose(self) -> None:
        self.engine.dispose()
