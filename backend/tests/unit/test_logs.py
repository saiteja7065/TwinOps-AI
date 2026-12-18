import json
import logging
import sys

import pytest

from app.logs import JsonFormatter, configure_logging, request_id_var
from app.main import create_app
from tests.conftest import local_client

SECRET = "a-database-password"


def format_record(message, *args, exc_info=None, **extra):
    record = logging.LogRecord("test", logging.INFO, __file__, 1, message, args, exc_info)
    record.__dict__.update(extra)
    return json.loads(JsonFormatter(secrets=(SECRET,)).format(record))


def test_only_approved_fields_are_written():
    entry = format_record("hello %s", "world", status=200, authorization="Bearer abc")
    assert entry["message"] == "hello world"
    assert entry["status"] == 200
    assert "authorization" not in entry


def test_secrets_and_url_credentials_are_redacted():
    entry = format_record("using %s at postgresql://user:other@127.0.0.1/db", SECRET)
    assert entry["message"] == "using [redacted] at postgresql://[redacted]@127.0.0.1/db"


def test_secrets_are_redacted_in_every_field():
    token = request_id_var.set(f"id-{SECRET}")
    try:
        entry = format_record("hello", route=f"/{SECRET}", code=SECRET)
    finally:
        request_id_var.reset(token)
    assert SECRET not in json.dumps(entry)
    assert entry["request_id"] == "id-[redacted]"


def test_request_id_containing_the_password_is_replaced(make_settings):
    settings = make_settings(db_password=SECRET)
    with local_client(create_app(settings)) as client:
        response = client.get("/health/live", headers={"X-Request-ID": f"id-{SECRET}"})
    assert SECRET not in str(response.headers) + response.text


def test_exception_text_is_dropped_but_its_location_is_kept():
    try:
        raise ValueError(f"failed with {SECRET}")
    except ValueError:
        entry = format_record("boom", exc_info=sys.exc_info())
    assert entry["error_type"] == "ValueError"
    assert entry["error_at"][0].startswith("tests/unit/test_logs.py:")  # not the whole path
    assert SECRET not in json.dumps(entry)


@pytest.fixture
def restore_logging():
    root = logging.getLogger()
    handlers, level = root.handlers[:], root.level
    yield
    root.handlers[:] = handlers
    root.setLevel(level)


def test_request_logs_contain_no_client_text_or_secrets(
    make_settings, capsys, monkeypatch, restore_logging
):
    # The test's own HTTP client logs the URLs it calls. Only the API's output matters here.
    monkeypatch.setattr(logging.getLogger("httpx"), "disabled", True)
    settings = make_settings(db_password=SECRET, db_connect_timeout_s=2)
    configure_logging("INFO", secrets=(SECRET,))
    app = create_app(settings)

    @app.get("/test/crash/{name}")
    def crash(name: str) -> None:
        raise RuntimeError(f"{name} {SECRET}")

    with local_client(app) as client:
        client.get(
            "/test/crash/client-text?token=query-text", headers={"Authorization": "hdr-text"}
        )
        client.get("/health/ready", headers={"X-Request-ID": "trace-me-0001"})

    output = capsys.readouterr().out
    for private in (SECRET, "client-text", "query-text", "hdr-text"):
        assert private not in output
    entries = [json.loads(line) for line in output.splitlines()]
    access = [entry for entry in entries if entry["logger"] == "app.access"]
    assert [(entry["route"], entry["status"]) for entry in access] == [
        ("/test/crash/{name}", 500),
        ("/health/ready", 503),
    ]
    assert all(entry["duration_ms"] >= 0 for entry in access)
    traced = [entry for entry in entries if entry["request_id"] == "trace-me-0001"]
    assert {entry["logger"] for entry in traced} == {"app.errors", "app.access"}
