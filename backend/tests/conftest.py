import os
import secrets
import subprocess
import sys
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import SecretStr

from app.config import Settings
from app.main import create_app

BACKEND = Path(__file__).resolve().parents[1]
COMPOSE = BACKEND.parent / "infrastructure" / "compose.backend-test.yml"
TEST_PORT = 55432
UNUSED_PORT = 55439
ROLES = ("bootstrap", "migrator", "seed", "runtime")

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
    passwords: dict[str, str] = field(
        default_factory=lambda: {role: secrets.token_urlsafe(24) for role in ROLES}, repr=False
    )

    @property
    def runtime_password(self) -> str:
        return self.passwords["runtime"]

    def secret(self, role: str) -> SecretStr:
        return SecretStr(self.passwords[role])

    def compose(self, *args: str) -> str:
        env = os.environ | {
            f"TWINOPS_{role.upper()}_DB_PASSWORD": password
            for role, password in self.passwords.items()
        }
        command = ["docker", "compose", "-f", str(COMPOSE), *args]
        done = subprocess.run(
            command, env=env, check=True, capture_output=True, text=True, timeout=180
        )
        return done.stdout.strip()

    def psql(self, sql: str, database: str = "twinops_test") -> str:
        """Run SQL as the administrator, inside the container."""
        login = ["-U", "twinops_bootstrap", "-d", database]
        options = ["-v", "ON_ERROR_STOP=1", "-Atq", "-c", sql]
        return self.compose("exec", "-T", "postgres", "psql", *login, *options)

    def bootstrap(self, database: str) -> None:
        login = ["-U", "twinops_bootstrap", "-d", database]
        script = "/docker-entrypoint-initdb.d/bootstrap.sql"
        self.compose("exec", "-T", "postgres", "psql", *login, "-f", script)

    def create(self, database: str) -> None:
        self.psql(f'CREATE DATABASE "{database}"')
        self.bootstrap(database)

    def copy(self, source: str, database: str) -> None:
        """A quick copy with data. Connection limits are not copied, so bootstrap adds them."""
        self.psql(f'CREATE DATABASE "{database}" TEMPLATE "{source}"')
        self.bootstrap(database)

    def drop(self, database: str) -> None:
        self.psql(f'DROP DATABASE "{database}" WITH (FORCE)')

    def seeding(self, *args: str, database: str) -> subprocess.CompletedProcess[str]:
        """Run the loader exactly as a developer does, in its own process."""
        env = os.environ | {
            "TWINOPS_SEED_DB_PORT": str(TEST_PORT),
            "TWINOPS_SEED_DB_NAME": database,
            "TWINOPS_SEED_DB_PASSWORD": self.passwords["seed"],
        }
        command = [sys.executable, "-m", "seeding", *args]
        return subprocess.run(
            command, cwd=BACKEND, env=env, capture_output=True, text=True, timeout=120
        )

    def migrate(self, *args: str, database: str = "twinops_test") -> None:
        """Run Alembic exactly as a developer does, in its own process."""
        env = os.environ | {
            "TWINOPS_MIGRATION_DB_PORT": str(TEST_PORT),
            "TWINOPS_MIGRATION_DB_NAME": database,
            "TWINOPS_MIGRATION_DB_PASSWORD": self.passwords["migrator"],
        }
        command = [sys.executable, "-m", "alembic", *args]
        subprocess.run(
            command, cwd=BACKEND, env=env, check=True, capture_output=True, text=True, timeout=60
        )

    def start(self) -> None:
        self.compose("up", "-d", "--wait")
        self.migrate("upgrade", "head")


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
