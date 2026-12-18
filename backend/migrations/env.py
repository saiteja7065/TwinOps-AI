"""Runs migrations as twinops_migrator. The API never imports this file."""

from pathlib import Path
from typing import Literal

from alembic import context
from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import URL, create_engine, pool

from app.models import Base

BACKEND = Path(__file__).resolve().parents[1]


class MigrationSettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="TWINOPS_MIGRATION_",
        env_file=BACKEND / ".env.migration",
        extra="forbid",
        hide_input_in_errors=True,
    )

    db_host: Literal["127.0.0.1"] = "127.0.0.1"
    db_port: int = Field(default=5432, ge=1024, le=65535)
    db_name: str = "twinops"
    db_password: SecretStr = Field(min_length=16)


def run() -> None:
    if context.is_offline_mode():
        raise SystemExit("Offline SQL output is not supported. Connect to a database.")
    settings = MigrationSettings()
    url = URL.create(
        "postgresql+psycopg",
        username="twinops_migrator",
        password=settings.db_password.get_secret_value(),
        host=settings.db_host,
        port=settings.db_port,
        database=settings.db_name,
    )
    # Give up quickly instead of queueing behind a busy table and blocking everyone else.
    options = "-c lock_timeout=5000 -c statement_timeout=60000"
    engine = create_engine(
        url,
        poolclass=pool.NullPool,
        hide_parameters=True,
        connect_args={"connect_timeout": 5, "options": options},
    )
    with engine.connect() as connection:
        context.configure(connection=connection, target_metadata=Base.metadata)
        with context.begin_transaction():  # all or nothing, including the revision number
            context.run_migrations()


run()
