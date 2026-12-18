"""Validated settings. The process refuses to start if anything is missing or unsafe."""

import re
from pathlib import Path
from typing import Literal, Self
from uuid import UUID

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

ENV_FILE = Path(__file__).resolve().parents[1] / ".env"
OTHER_ROLES = {"postgres", "twinops_bootstrap", "twinops_migrator", "twinops_seed"}
LOCAL_ORIGIN = re.compile(r"http://(127\.0\.0\.1|localhost):\d{1,5}")


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="TWINOPS_",
        env_file=ENV_FILE,
        extra="forbid",
        frozen=True,
        hide_input_in_errors=True,  # a validation error must never print a password
    )

    # Required on purpose. There is no production value: real authentication does not exist yet.
    environment: Literal["development", "test"]

    # The one identity this server acts for. Unset means no tenant data can be read.
    local_principal: str | None = Field(default=None, min_length=1, max_length=100)
    local_organization_id: UUID | None = None

    # Literal types make any non-loopback address a startup error.
    api_host: Literal["127.0.0.1"] = "127.0.0.1"
    api_port: int = Field(default=8000, ge=1024, le=65535)
    cors_origins: tuple[str, ...] = ("http://127.0.0.1:5173",)
    max_concurrent_requests: int = Field(default=16, ge=1, le=16)
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"

    db_host: Literal["127.0.0.1"] = "127.0.0.1"
    db_port: int = Field(default=5432, ge=1024, le=65535)
    db_name: str = Field(min_length=1, max_length=63)
    db_user: str = Field(min_length=1, max_length=63)
    db_password: SecretStr = Field(min_length=16)

    # Approved ceilings (architecture section 10). They can be lowered, not raised.
    db_pool_size: int = Field(default=5, ge=1, le=5)
    db_max_overflow: int = Field(default=2, ge=0, le=2)
    db_pool_timeout_s: int = Field(default=5, ge=1, le=5)
    db_connect_timeout_s: int = Field(default=5, ge=2, le=5)
    db_statement_timeout_ms: int = Field(default=5000, ge=100, le=5000)
    db_lock_timeout_ms: int = Field(default=2000, ge=100, le=2000)

    @field_validator("cors_origins")
    @classmethod
    def only_local_origins(cls, origins: tuple[str, ...]) -> tuple[str, ...]:
        if not all(LOCAL_ORIGIN.fullmatch(origin) for origin in origins):
            raise ValueError("origins must look like http://127.0.0.1:<port>")
        return origins

    @field_validator("db_user")
    @classmethod
    def no_other_role(cls, user: str) -> str:
        if user in OTHER_ROLES:
            raise ValueError("the API must use the read-only runtime role")
        return user

    @model_validator(mode="after")
    def whole_identity(self) -> Self:
        if (self.local_principal is None) != (self.local_organization_id is None):
            raise ValueError("local_principal and local_organization_id must be set together")
        return self
