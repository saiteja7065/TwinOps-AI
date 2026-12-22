import os
import secrets
import subprocess
import sys
from collections.abc import Callable, Iterator
from contextlib import contextmanager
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
# Two runs can work side by side if one uses another port, and with it another Compose project.
TEST_PORT = int(os.environ.get("TWINOPS_TEST_PORT", "55432"))
OUTAGE_PORT = TEST_PORT + 1
SUFFIX = "" if TEST_PORT == 55432 else f"-{TEST_PORT}"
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
    """Controls one disposable PostgreSQL project. It can never reach the development one."""

    __test__ = False
    project: str = f"twinops-backend-test{SUFFIX}"
    port: int = TEST_PORT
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
        env["TWINOPS_TEST_DB_PORT"] = str(self.port)
        command = ["docker", "compose", "-p", self.project, "-f", str(COMPOSE), *args]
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

    def restore(self, source: str, database: str) -> None:
        """A logical backup of one database, restored into a new one, as the setup guide says."""
        self.psql(f'CREATE DATABASE "{database}"')
        dump, login = f"{database}.dump", "-U twinops_bootstrap -d"
        command = (
            f"pg_dump -Fc {login} {source} -f {dump}"
            f" && pg_restore --exit-on-error --single-transaction {login} {database} {dump}"
            f" && rm {dump}"
        )
        self.compose("exec", "-T", "-w", "/tmp", "postgres", "sh", "-c", command)  # noqa: S108
        self.bootstrap(database)

    def drop(self, database: str) -> None:
        self.psql(f'DROP DATABASE "{database}" WITH (FORCE)')

    def seeding(self, *args: str, database: str) -> subprocess.CompletedProcess[str]:
        """Run the loader exactly as a developer does, in its own process."""
        env = os.environ | {
            "TWINOPS_SEED_DB_PORT": str(self.port),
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
            "TWINOPS_MIGRATION_DB_PORT": str(self.port),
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

    @contextmanager
    def running(self) -> Iterator["TestDatabase"]:
        """Started and migrated, and removed afterwards whatever happens, even if starting fails."""
        self.compose("down", "-v")  # leftovers from an interrupted run
        try:
            self.start()
            yield self
        finally:
            self.compose("down", "-v")

    def settings(self, make_settings: MakeSettings) -> Settings:
        return make_settings(
            db_port=self.port,
            db_password=self.runtime_password,
            db_statement_timeout_ms=1000,
            db_connect_timeout_s=2,
        )


@pytest.fixture(scope="session")
def test_database() -> Iterator[TestDatabase]:
    """Shared by the whole run. Never stop it: that erases what other fixtures built in it."""
    with TestDatabase().running() as database:
        yield database


@pytest.fixture
def outage_database() -> Iterator[TestDatabase]:
    """A server for one test, which may stop or destroy it."""
    with TestDatabase(
        project=f"twinops-backend-outage{SUFFIX}", port=OUTAGE_PORT
    ).running() as database:
        yield database


@pytest.fixture
def live_settings(make_settings: MakeSettings, test_database: TestDatabase) -> Settings:
    return test_database.settings(make_settings)


@pytest.fixture
def online_app(live_settings: Settings) -> FastAPI:
    return create_app(live_settings)


@pytest.fixture
def online(online_app: FastAPI) -> Iterator[TestClient]:
    with local_client(online_app) as client:
        yield client


@pytest.fixture
def outage_client(
    make_settings: MakeSettings, outage_database: TestDatabase
) -> Iterator[TestClient]:
    with local_client(create_app(outage_database.settings(make_settings))) as client:
        yield client
