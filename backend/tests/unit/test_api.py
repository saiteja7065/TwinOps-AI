import threading

import pytest
from fastapi import HTTPException
from sqlalchemy.exc import TimeoutError as PoolTimeoutError

from app.main import create_app
from tests.conftest import local_client

ORIGIN = "http://127.0.0.1:5173"


def assert_problem(response, status, code):
    assert response.status_code == status
    assert response.headers["content-type"] == "application/problem+json"
    body = response.json()
    assert body["status"] == status and body["code"] == code
    assert body["request_id"] == response.headers["x-request-id"]
    return body


def test_liveness_needs_no_database(offline):
    response = offline.get("/health/live")
    assert response.status_code == 200
    assert response.json()["data"] == {"status": "alive"}
    assert response.json()["meta"] == {
        "request_id": response.headers["x-request-id"],
        "schema_version": "1.0",
    }


def test_readiness_fails_safely_without_database(offline):
    response = offline.get("/health/ready")
    body = assert_problem(response, 503, "DATABASE_UNAVAILABLE")
    assert body["instance"] == "/health/ready"
    for private in ("55439", "twinops_runtime", "twinops_test", "psycopg", "SELECT"):
        assert private not in response.text


def test_unknown_path_is_not_echoed(offline):
    response = offline.get("/private-looking-path")
    assert_problem(response, 404, "RESOURCE_NOT_FOUND")
    assert "private-looking-path" not in response.text


def test_wrong_method(offline):
    response = offline.post("/health/live")
    assert_problem(response, 405, "METHOD_NOT_ALLOWED")
    assert response.headers["allow"] == "GET"


def test_request_body_is_rejected(offline):
    response = offline.request("GET", "/health/live", content=b"x")
    assert_problem(response, 400, "BODY_NOT_SUPPORTED")


@pytest.mark.parametrize("host", ["evil.example", "127.0.0.1.evil.example", ""])
def test_foreign_host_is_rejected(offline, host):
    assert_problem(offline.get("/health/live", headers={"Host": host}), 400, "INVALID_HOST")


def test_api_documentation_is_not_served(offline):
    assert [offline.get(path).status_code for path in ("/docs", "/redoc", "/openapi.json")] == [
        404,
        404,
        404,
    ]


def test_safe_request_id_is_kept(offline):
    response = offline.get("/health/live", headers={"X-Request-ID": "client-id-0001"})
    assert response.headers["x-request-id"] == "client-id-0001"


@pytest.mark.parametrize("unsafe", ["short", "x" * 65, 'a" injected="1', "id with spaces"])
def test_unsafe_request_id_is_replaced(offline, unsafe):
    returned = offline.get("/health/live", headers={"X-Request-ID": unsafe}).headers["x-request-id"]
    assert returned != unsafe and len(returned) == 32


def test_cors_allows_only_the_configured_origin(offline):
    allowed = offline.get("/health/live", headers={"Origin": ORIGIN})
    assert allowed.headers["access-control-allow-origin"] == ORIGIN
    assert "access-control-allow-credentials" not in allowed.headers

    denied = offline.get("/health/live", headers={"Origin": "https://evil.example"})
    assert "access-control-allow-origin" not in denied.headers


@pytest.mark.parametrize(
    ("origin", "method", "status"),
    [(ORIGIN, "GET", 200), (ORIGIN, "DELETE", 400), ("https://evil.example", "GET", 400)],
)
def test_cors_preflight(offline, origin, method, status):
    headers = {"Origin": origin, "Access-Control-Request-Method": method}
    assert offline.options("/health/live", headers=headers).status_code == status


def test_validation_errors_do_not_echo_input(offline_app):
    @offline_app.get("/test/validation/{item_id}")
    def validated(item_id: int, filters: str, limit: int) -> None: ...

    with local_client(offline_app) as client:
        response = client.get("/test/validation/hostile-id?limit=hostile-limit")
    body = assert_problem(response, 422, "VALIDATION_ERROR")
    assert body["instance"] == "/test/validation/{item_id}"
    assert body["errors"] == [
        {"field": "path.item_id", "code": "int_parsing"},
        {"field": "query.filters", "code": "missing"},
        {"field": "query.limit", "code": "int_parsing"},
    ]
    assert "hostile" not in response.text


def test_framework_error_detail_is_not_exposed(offline_app):
    @offline_app.get("/test/http-error")
    def fail() -> None:
        raise HTTPException(403, "internal detail")

    with local_client(offline_app) as client:
        response = client.get("/test/http-error")
    assert_problem(response, 403, "HTTP_ERROR")
    assert "internal detail" not in response.text


def test_unexpected_error_is_hidden_and_readable_by_the_frontend(offline_app):
    @offline_app.get("/test/crash")
    def crash() -> None:
        raise RuntimeError("secret internals")

    with local_client(offline_app) as client:
        response = client.get("/test/crash", headers={"Origin": ORIGIN})
    assert_problem(response, 500, "INTERNAL_ERROR")
    assert "secret internals" not in response.text
    assert response.headers["access-control-allow-origin"] == ORIGIN


def test_exhausted_pool_is_reported_as_unavailable(offline_app):
    @offline_app.get("/test/pool")
    def exhausted() -> None:
        raise PoolTimeoutError("QueuePool limit of size 5")

    with local_client(offline_app) as client:
        assert_problem(client.get("/test/pool"), 503, "DATABASE_UNAVAILABLE")


def test_overload_is_refused_but_liveness_still_answers(make_settings):
    app = create_app(make_settings(max_concurrent_requests=1))
    entered, release = threading.Event(), threading.Event()

    @app.get("/test/slow")
    def slow() -> str:
        entered.set()
        release.wait(10)
        return "done"

    with local_client(app) as client:
        first: list[int] = []
        worker = threading.Thread(target=lambda: first.append(client.get("/test/slow").status_code))
        worker.start()
        assert entered.wait(10)
        try:
            refused = client.get("/test/slow")
            alive = client.get("/health/live")
        finally:
            release.set()
            worker.join()
        assert_problem(refused, 429, "TOO_MANY_REQUESTS")
        assert refused.headers["retry-after"] == "1"
        assert alive.status_code == 200
        assert first == [200]
        assert client.get("/test/slow").status_code == 200  # the slot was given back
