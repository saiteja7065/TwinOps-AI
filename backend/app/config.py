"""Validated settings. The process refuses to start if anything is missing or unsafe."""

import re
from pathlib import Path
from typing import Annotated, Literal, Self, get_args
from uuid import UUID

from pydantic import Field, SecretStr, StringConstraints, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

API_PREFIX = "/api/v1"
ENV_FILE = Path(__file__).resolve().parents[1] / ".env"
LOCAL_ORIGIN = re.compile(r"http://(127\.0\.0\.1|localhost):(\d{1,5})")

Principal = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
# One for each kind of data the API can return.
Capability = Literal[
    "context:read",
    "campuses:read",
    "buildings:read",
    "meters:read",
    "digital_twin:read",
    "energy:read",
    "alerts:read",
]


class ConnectionSettings(BaseSettings):
    """How to reach the local database. Each program adds its own role and settings file."""

    db_host: Literal["127.0.0.1"] = "127.0.0.1"
    db_port: int = Field(default=5432, ge=1024, le=65535)
    db_name: str = Field(min_length=1, max_length=63)
    db_user: str
    db_password: SecretStr = Field(min_length=16)

    # Approved ceilings (architecture section 10). They can be lowered, not raised.
    db_pool_size: int = Field(default=5, ge=1, le=5)
    db_max_overflow: int = Field(default=2, ge=0, le=2)
    db_pool_timeout_s: int = Field(default=5, ge=1, le=5)
    db_connect_timeout_s: int = Field(default=5, ge=2, le=5)
    db_statement_timeout_ms: int = Field(default=5000, ge=100, le=5000)
    db_lock_timeout_ms: int = Field(default=2000, ge=100, le=2000)


class Settings(ConnectionSettings):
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
    local_principal: Principal | None = None
    local_organization_id: UUID | None = None
    local_capabilities: frozenset[Capability] = frozenset(get_args(Capability))

    # Literal types make any non-loopback address a startup error.
    api_host: Literal["127.0.0.1"] = "127.0.0.1"
    api_port: int = Field(default=8000, ge=1024, le=65535)
    cors_origins: tuple[str, ...] = ("http://127.0.0.1:5173",)
    max_concurrent_requests: int = Field(default=16, ge=1, le=16)
    # Serves /docs and /openapi.json. The /docs page loads its scripts from cdn.jsdelivr.net.
    api_docs: bool = False
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"

    db_user: Literal["twinops_runtime"]  # the only role whose privileges readiness accepts

    @field_validator("cors_origins")
    @classmethod
    def only_local_origins(cls, origins: tuple[str, ...]) -> tuple[str, ...]:
        for origin in origins:
            match = LOCAL_ORIGIN.fullmatch(origin)
            if not match or not 1 <= int(match[2]) <= 65535:
                raise ValueError("origins must look like http://127.0.0.1:<port>")
        return origins

    @model_validator(mode="after")
    def whole_identity(self) -> Self:
        if (self.local_principal is None) != (self.local_organization_id is None):
            raise ValueError("local_principal and local_organization_id must be set together")
        return self
