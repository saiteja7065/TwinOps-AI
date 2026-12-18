"""The loader's own settings. They share nothing with the API's, whose role cannot write."""

from typing import Literal

from pydantic_settings import SettingsConfigDict

from app.config import ENV_FILE, ConnectionSettings


class SeedSettings(ConnectionSettings):
    model_config = SettingsConfigDict(
        env_prefix="TWINOPS_SEED_",
        env_file=ENV_FILE.with_name(".env.seed"),
        extra="forbid",
        frozen=True,
        hide_input_in_errors=True,
    )

    db_name: str = "twinops"
    db_user: Literal["twinops_seed"] = "twinops_seed"
    db_pool_size: Literal[1] = 1
    db_max_overflow: Literal[0] = 0
