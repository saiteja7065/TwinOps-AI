"""Overload, abandoned requests, lost connections and restarts, on a real server process."""

import os
import signal
import socket
import subprocess
import sys
import threading
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager

import httpx
import pytest
from sqlalchemy import text

from seeding.dataset import build
from tests.conftest import BACKEND
from tests.integration.conftest import V1, assert_problem, get

pytestmark = pytest.mark.integration

DEMO, ISOLATION = build()
MAIN = "f61370cf-74ab-5f49-bf49-1c4110a62f98"
BUILDINGS = f"{V1}/campuses/{MAIN}/buildings"
PORT = 58081
WINDOWS = sys.platform == "win32"


class Server:
    """The API as a developer starts it: python -m app, in its own process."""

    def __init__(self, test_database, database, log, **settings):
        self.log = log
        self.env = os.environ | {
            "TWINOPS_ENVIRONMENT": "test",
            "TWINOPS_API_PORT": str(PORT),
            "TWINOPS_DB_PORT": str(test_database.port),
            "TWINOPS_DB_NAME": database,
            "TWINOPS_DB_USER": "twinops_runtime",
            "TWINOPS_DB_PASSWORD": test_database.runtime_password,
            "TWINOPS_LOCAL_PRINCIPAL": "tester",
            "TWINOPS_LOCAL_ORGANIZATION_ID": str(DEMO.id),
            **settings,
        }
        self.process = None

    def start(self):
        # A new group, so that asking the API to stop does not also stop pytest.
        group = {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP} if WINDOWS else {}
        with self.log.open("a") as output:
            self.process = subprocess.Popen(
                [sys.executable, "-m", "app"],
                cwd=BACKEND,
                env=self.env,
                stdout=output,
                stderr=subprocess.STDOUT,
                **group,
            )
        deadline = time.monotonic() + 20
        while True:
            try:
                return self.get("/health/live")
            except httpx.TransportError:
                running = self.process.poll() is None and time.monotonic() < deadline
                assert running, self.log.read_text()
                time.sleep(0.1)

    def get(self, path, **kwargs):
        return httpx.get(f"http://127.0.0.1:{PORT}{path}", timeout=30, **kwargs)

    def ask_to_stop(self):
        """What Ctrl+C does."""
        self.process.send_signal(signal.CTRL_BREAK_EVENT if WINDOWS else signal.SIGINT)

    def kill(self):
        if self.process and self.process.poll() is None:
            self.process.kill()
            self.process.wait(15)


@pytest.fixture
def server(test_database, reference, tmp_path):
    server = Server(test_database, reference, tmp_path / "api.log")
    server.start()
    yield server
    server.kill()


@pytest.fixture
def locked(connect_as, reference):
    """Queries on buildings wait while this is open."""

    @contextmanager
    def lock():
        with connect_as("migrator", db_name=reference).engine.connect() as holder:
            holder.execute(text("SET TRANSACTION READ WRITE"))
            holder.execute(text("LOCK TABLE buildings IN ACCESS EXCLUSIVE MODE"))
            yield
            holder.rollback()

    return lock


def sessions(test_database, condition="true"):
    """Of the API's own role. The lock in these tests is held by another one."""
    return int(
        test_database.psql(
            "SELECT count(*) FROM pg_stat_activity WHERE usename = 'twinops_runtime'"
            f" AND datname = 'twinops_reference' AND {condition}"
        )
    )


def wait_until(condition, seconds=15):
    deadline = time.monotonic() + seconds
    while not condition():
        assert time.monotonic() < deadline, "it did not happen in time"
        time.sleep(0.1)


def test_overload_is_bounded_and_ends_by_itself(server, locked, test_database):
    """40 clients at once while one table is locked. Nothing may queue without a limit."""
    with ThreadPoolExecutor(40) as clients:
        with locked():
            started = time.monotonic()
            waiting = [clients.submit(server.get, BUILDINGS) for _ in range(40)]
            wait_until(lambda: sum(reply.done() for reply in waiting) >= 24)
            assert server.get("/health/live").status_code == 200
            assert time.monotonic() - started < 5
            replies = [reply.result() for reply in waiting]
            elapsed = time.monotonic() - started
            assert sessions(test_database) <= 7  # pool size 5, overflow 2
        statuses = Counter(reply.status_code for reply in replies)
        assert set(statuses) == {429, 503}
        assert statuses[503] == 16  # the admitted ones: refused by the lock or pool time limit
        assert elapsed < 12
        for reply in replies:
            body = reply.json()
            assert body["code"] in {"TOO_MANY_REQUESTS", "DATABASE_UNAVAILABLE"}
            assert body["request_id"] == reply.headers["x-request-id"]
        after = list(clients.map(server.get, [BUILDINGS] * 10))
    assert {reply.status_code for reply in after} == {200}
    assert server.get("/health/ready").status_code == 200


def test_clients_that_leave_do_not_keep_anything(server, locked, test_database):
    """Three rounds of 16 fill every request slot, if leaving did not give it back."""
    for _ in range(3):
        with locked():
            for _ in range(16):
                with socket.create_connection(("127.0.0.1", PORT), timeout=5) as client:
                    client.sendall(f"GET {BUILDINGS} HTTP/1.1\r\nHost: 127.0.0.1\r\n\r\n".encode())
            time.sleep(0.3)
        wait_until(lambda: server.get("/health/ready").status_code == 200)
    wait_until(lambda: sessions(test_database, "state <> 'idle'") == 0)
    with ThreadPoolExecutor(10) as clients:
        replies = list(clients.map(server.get, [BUILDINGS] * 10))
    assert {reply.status_code for reply in replies} == {200}


def test_stopping_finishes_the_current_request_and_a_restart_works(server, locked, test_database):
    with ThreadPoolExecutor(1) as clients:
        with locked():
            reply = clients.submit(server.get, BUILDINGS)
            wait_until(lambda: sessions(test_database, "wait_event_type = 'Lock'") == 1)
            server.ask_to_stop()
            time.sleep(0.5)
            assert not reply.done()
        assert reply.result().status_code == 200
    assert server.process.wait(15) is not None
    assert "Traceback" not in server.log.read_text()
    assert sessions(test_database) == 0
    with pytest.raises(httpx.ConnectError):
        server.get("/health/live")

    server.start()
    assert server.get("/health/ready").status_code == 200
    assert server.get(BUILDINGS).status_code == 200


def test_a_killed_server_leaves_nothing_that_stops_the_next_one(server, test_database):
    assert server.get(BUILDINGS).status_code == 200
    server.kill()
    wait_until(lambda: sessions(test_database) == 0)
    server.start()
    assert server.get(BUILDINGS).status_code == 200


def test_connections_ended_by_the_server_are_replaced(client_for, reference, test_database):
    """As after a database restart: the pool still holds connections that no longer work."""
    client = client_for(DEMO.id)
    pool = client.app.state.database.engine.pool
    with ThreadPoolExecutor(5) as clients:
        list(clients.map(lambda _: get(client, "campuses"), range(20)))
    assert pool.checkedin() >= 1
    test_database.psql(
        "SELECT pg_terminate_backend(pid, 5000) FROM pg_stat_activity"
        " WHERE application_name = 'twinops-api'"
    )
    for _ in range(10):
        get(client, "campuses")
    assert pool.checkedout() == 0


def test_a_full_pool_is_a_503_and_recovers(client_for, reference):
    client = client_for(DEMO.id, db_pool_timeout_s=1)
    engine = client.app.state.database.engine
    held = [engine.connect() for _ in range(7)]
    try:
        started = time.monotonic()
        assert_problem(client, "campuses", 503, "DATABASE_UNAVAILABLE")
        assert time.monotonic() - started < 3
        assert client.get("/health/live").status_code == 200
    finally:
        for connection in held:
            connection.close()
    get(client, "campuses")
    assert engine.pool.checkedout() == 0


def test_repeated_failures_keep_connections_and_tenants_clean(client_for, reference):
    """Two servers share the database. Good and bad requests are mixed on five threads each."""
    unknown = "00000000-0000-4000-8000-000000000000"
    overview = f"campuses/{MAIN}/energy/overview"
    calls = [
        (f"campuses/{unknown}", 404),
        ("campuses/not-a-uuid", 422),
        (f"{overview}?period=1y", 422),
        (f"{overview}?building_id={unknown}", 404),
        ("campuses?organization_id=" + str(ISOLATION.id), 422),
        ("campuses", 200),
    ] * 15
    failures = []

    def use(organization):
        client = client_for(organization.id)
        names = {campus["name"] for campus in get(client, "campuses")["data"]}

        def call(item):
            path, status = item
            response = client.get(f"{V1}/{path}")
            if organization is ISOLATION and MAIN in path and status == 200:
                status = 404
            if response.status_code != status:
                failures.append((path, response.status_code))
            if path == "campuses" and {c["name"] for c in response.json()["data"]} != names:
                failures.append((path, "another organization's rows"))

        with ThreadPoolExecutor(5) as clients:
            list(clients.map(call, calls))
        engine = client.app.state.database.engine
        assert engine.pool.checkedout() == 0
        assert engine.pool.checkedin() <= 5
        with client.app.state.database.transaction() as session:
            assert session.scalar(text("SELECT count(*) FROM campuses")) == 0
        return names

    seen = {}
    threads = [
        threading.Thread(target=lambda o=o: seen.update({o.name: use(o)}))
        for o in (DEMO, ISOLATION)
    ]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert failures == []
    assert len(seen) == 2 and not set.intersection(*seen.values())
