import os
import secrets
import subprocess
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app

COMPOSE = Path(__file__).resolve().parents[2] / "infrastructure" / "compose.backend-test.yml"
TEST_PORT = 55432
UNUSED_PORT = 55439

MakeSettings = Callable[..., Settings]


@pytest.fixture(autouse=True)
def no_ambient_settings(monkeypatch: pytest.MonkeyPatch) -> None:
    """Tests never read the developer's own variables."""
    for name in list(os.environ):
        if name.startswith("TWINOPS_"):
            monkeypatch.delenv(name)


@pytest.fixture
def make_settings() -> MakeSettings:
    def make(**overrides: object) -> Settings:
        values: dict[str, object] = {
            "environment": "test",
            "db_port": UNUSED_PORT,
            "db_name": "twinops_test",
            "db_user": "twinops_runtime",
            "db_password": "unit-test-password-value",
        }
        return Settings(_env_file=None, **(values | overrides))  # type: ignore[arg-type]

    return make


def local_client(app: FastAPI) -> TestClient:
    return TestClient(app, base_url="http://127.0.0.1", raise_server_exceptions=False)


@pytest.fixture
def offline_app(make_settings: MakeSettings) -> FastAPI:
    """An application whose database does not exist."""
    return create_app(make_settings(db_connect_timeout_s=2))


@pytest.fixture
def offline(offline_app: FastAPI) -> Iterator[TestClient]:
    with local_client(offline_app) as client:
        yield client


@dataclass
class TestDatabase:
    """Controls the disposable PostgreSQL project. It can never reach the development one."""

    __test__ = False
    bootstrap_password: str = field(default_factory=lambda: secrets.token_urlsafe(24), repr=False)
    runtime_password: str = field(default_factory=lambda: secrets.token_urlsafe(24), repr=False)

    def compose(self, *args: str) -> None:
        env = os.environ | {
            "TWINOPS_BOOTSTRAP_DB_PASSWORD": self.bootstrap_password,
            "TWINOPS_RUNTIME_DB_PASSWORD": self.runtime_password,
        }
        command = ["docker", "compose", "-f", str(COMPOSE), *args]
        subprocess.run(command, env=env, check=True, capture_output=True, timeout=180)

    def start(self) -> None:
        self.compose("up", "-d", "--wait")


@pytest.fixture(scope="session")
def test_database() -> Iterator[TestDatabase]:
    database = TestDatabase()
    database.compose("down", "-v")  # leftovers from an interrupted run
    database.start()
    yield database
    database.compose("down", "-v")


@pytest.fixture
def live_settings(make_settings: MakeSettings, test_database: TestDatabase) -> Settings:
    return make_settings(
        db_port=TEST_PORT,
        db_password=test_database.runtime_password,
        db_statement_timeout_ms=1000,
        db_connect_timeout_s=2,
    )


@pytest.fixture
def online_app(live_settings: Settings) -> FastAPI:
    return create_app(live_settings)


@pytest.fixture
def online(online_app: FastAPI) -> Iterator[TestClient]:
    with local_client(online_app) as client:
        yield client
