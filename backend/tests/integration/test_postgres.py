"""Runs against a real, disposable PostgreSQL 17 using the role the API uses."""

import time

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DataError, OperationalError, ProgrammingError
from sqlalchemy.exc import TimeoutError as PoolTimeoutError

from app.db import Database
from app.main import create_app
from tests.conftest import local_client
from tests.integration.conftest import writing

pytestmark = pytest.mark.integration


@pytest.fixture
def database(live_settings):
    database = Database(live_settings)
    yield database
    database.dispose()


def scalar(database, sql):
    with database.transaction() as session:
        return session.execute(text(sql)).scalar()


def test_ready_with_real_database(online):
    response = online.get("/health/ready")
    assert response.status_code == 200
    assert response.json()["data"] == {
        "status": "ready",
        "database": "ok",
        "migrations": "current",
    }


def test_wrong_password_is_a_safe_503(make_settings, live_settings):
    settings = make_settings(db_port=live_settings.db_port, db_password="not-the-right-password")
    with local_client(create_app(settings)) as client:
        response = client.get("/health/ready")
    assert response.status_code == 503
    assert "password" not in response.text


def test_privileged_role_is_not_ready(online, test_database):
    def alter(option):
        sql = f"ALTER ROLE twinops_runtime {option}"
        psql = ["psql", "-U", "twinops_bootstrap", "-d", "twinops_test", "-c", sql]
        test_database.compose("exec", "-T", "postgres", *psql)

    alter("CREATEDB")
    try:
        response = online.get("/health/ready")
    finally:
        alter("NOCREATEDB")
    assert response.status_code == 503
    assert response.json()["code"] == "DATABASE_BASELINE_INVALID"
    assert online.get("/health/ready").status_code == 200


def test_session_settings_reach_postgres(database):
    expected = {
        "statement_timeout": "1s",
        "lock_timeout": "2s",
        "idle_in_transaction_session_timeout": "10s",
        "transaction_read_only": "on",
        "TimeZone": "UTC",
        "application_name": "twinops-api",
    }
    assert {name: scalar(database, f"SHOW {name}") for name in expected} == expected


@pytest.mark.parametrize(
    "statement",
    [
        "CREATE TABLE public.forbidden (id int)",
        "CREATE SCHEMA forbidden",
        "CREATE TEMP TABLE forbidden (id int)",
        "CREATE ROLE forbidden",
        "SET ROLE twinops_bootstrap",
        "SELECT rolpassword FROM pg_authid",
    ],
)
def test_runtime_role_has_no_power(database, statement):
    """The role can switch read-only mode off, so its privileges must hold without it."""
    with pytest.raises(ProgrammingError) as error, writing(database, None) as session:
        session.execute(text(statement))
    assert error.value.orig.sqlstate == "42501"  # insufficient_privilege


def test_server_log_never_contains_values_from_a_failed_query(database, test_database):
    marker = f"private{time.time_ns()}"
    with pytest.raises(DataError, match=marker), database.transaction() as session:
        session.execute(text("SELECT CAST(:value AS integer)"), {"value": marker})
    log = test_database.compose("logs", "postgres")
    assert "ready to accept connections" in log
    assert marker not in log


def test_runtime_role_cannot_open_other_databases(make_settings, live_settings):
    database = Database(live_settings.model_copy(update={"db_name": "postgres"}))
    with pytest.raises(OperationalError, match="permission denied"):
        scalar(database, "SELECT 1")


def test_failed_transaction_is_rolled_back_and_returned(database):
    with pytest.raises(RuntimeError), database.transaction() as session:
        session.execute(text("SELECT set_config('app.probe', 'leaked', true)"))
        raise RuntimeError
    assert database.engine.pool.checkedout() == 0
    assert scalar(database, "SELECT current_setting('app.probe', true)") in (None, "")
    assert database.engine.pool.checkedin() == 1  # the same connection was reused


def test_slow_query_is_cancelled_and_pool_recovers(online_app):
    database = online_app.state.database

    @online_app.get("/test/slow-query")
    def slow_query() -> None:
        scalar(database, "SELECT pg_sleep(30)")

    with local_client(online_app) as client:
        started = time.monotonic()
        response = client.get("/test/slow-query")
        assert response.json()["code"] == "DATABASE_UNAVAILABLE"
        assert time.monotonic() - started < 5
        assert database.engine.pool.checkedout() == 0
        assert client.get("/health/ready").status_code == 200


def test_pool_has_a_hard_limit(live_settings):
    limits = {"db_pool_size": 1, "db_max_overflow": 1, "db_pool_timeout_s": 1}
    database = Database(live_settings.model_copy(update=limits))
    with database.engine.connect(), database.engine.connect(), pytest.raises(PoolTimeoutError):
        database.engine.connect()
    assert scalar(database, "SELECT 1") == 1
    database.dispose()


def test_frozen_database_is_bounded_and_recovers(online, test_database):
    """A paused server accepts TCP but never replies, so only client deadlines can help."""
    assert online.get("/health/ready").status_code == 200
    test_database.compose("pause")
    try:
        started = time.monotonic()
        response = online.get("/health/ready")
        elapsed = time.monotonic() - started
        assert online.get("/health/live").status_code == 200
    finally:
        test_database.compose("unpause")
    assert response.status_code == 503
    assert elapsed < 8  # 2 s silent reply + 2 s reconnect, with room for a slow laptop
    assert online.get("/health/ready").status_code == 200


def test_outage_and_recovery(outage_client, outage_database):
    """Stopping a test server erases it, so this test has one of its own."""
    assert outage_client.get("/health/ready").status_code == 200
    outage_database.compose("stop")
    try:
        down = outage_client.get("/health/ready")
        alive = outage_client.get("/health/live")
    finally:
        outage_database.start()
    assert down.status_code == 503
    assert down.json()["code"] == "DATABASE_UNAVAILABLE"
    assert alive.status_code == 200
    assert outage_client.get("/health/ready").status_code == 200
