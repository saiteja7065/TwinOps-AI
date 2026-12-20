"""The published contract: complete, honest, and the same in OpenAPI and TypeScript."""

import importlib.util
import json
import shutil
import subprocess

import pytest
from fastapi.routing import APIRoute
from pydantic import TypeAdapter

from app.main import create_app
from app.openapi import EXAMPLES
from app.schemas import Problem
from app.security import Requires, tenant_session
from tests.conftest import BACKEND, local_client

REPOSITORY = BACKEND.parent
TSC = REPOSITORY / "frontend" / "node_modules" / "typescript" / "bin" / "tsc"
CAPABILITIES = {
    "/api/v1/context": "context:read",
    "/api/v1/campuses": "campuses:read",
    "/api/v1/campuses/{campus_id}": "campuses:read",
    "/api/v1/campuses/{campus_id}/buildings": "buildings:read",
    "/api/v1/buildings/{building_id}": "buildings:read",
    "/api/v1/buildings/{building_id}/meters": "meters:read",
    "/api/v1/campuses/{campus_id}/digital-twin": "digital_twin:read",
    "/api/v1/campuses/{campus_id}/energy/overview": "energy:read",
    "/api/v1/alerts": "alerts:read",
    "/api/v1/alerts/{alert_id}": "alerts:read",
}


@pytest.fixture(scope="module")
def script():
    path = REPOSITORY / "scripts" / "export_api_contract.py"
    spec = importlib.util.spec_from_file_location("export_api_contract", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def contract(script):
    return script.document()


def api_routes(app):
    """Included routers are nested, so walk them."""
    found = {}

    def walk(routes):
        for route in routes:
            if isinstance(route, APIRoute):
                found[route.path] = route
            elif inner := getattr(route, "original_router", None) or getattr(route, "router", None):
                walk(inner.routes)

    walk(app.routes)
    return found


def test_committed_files_match_the_code(script):
    for name, text in script.build().items():
        committed = (REPOSITORY / "docs" / "api" / name).read_text("utf-8")
        assert committed == text, f"{name} is out of date: run scripts/export_api_contract.py"


def test_the_contract_lists_exactly_the_approved_endpoints(contract):
    assert set(contract["paths"]) == {"/health/live", "/health/ready", *CAPABILITIES}
    assert all(set(item) == {"get"} for item in contract["paths"].values())
    ids = [item["get"]["operationId"] for item in contract["paths"].values()]
    assert len(set(ids)) == len(ids)


def test_every_domain_route_checks_its_capability_before_the_session(offline_app):
    """A route added later without a capability or a tenant session fails here."""
    routes = {p: r for p, r in api_routes(offline_app).items() if p.startswith("/api/")}
    assert set(routes) == set(CAPABILITIES)
    for path, route in routes.items():
        calls = [dependency.call for dependency in route.dependant.dependencies]
        checks = [call for call in calls if isinstance(call, Requires)]
        assert [check.capability for check in checks] == [CAPABILITIES[path]]
        assert calls.index(checks[0]) < calls.index(tenant_session)


def test_every_schema_is_fully_typed(contract):
    for name, schema in contract["components"]["schemas"].items():
        assert schema["type"] == "object", name
        if name not in ("Problem", "FieldError"):  # errors leave out what does not apply
            assert set(schema["required"]) == set(schema["properties"]), name


def test_errors_are_documented_as_problems(contract):
    for path, item in contract["paths"].items():
        responses = item["get"]["responses"]
        expected = {"200", "400", "500"}
        if path != "/health/live":
            expected |= {"429", "503"}
        if path.startswith("/api/"):
            expected |= {"401", "403", "422"}
        if "{" in path or path == "/api/v1/alerts":  # the filters of /alerts name a campus
            expected.add("404")
        assert set(responses) == expected, path
        for status in expected - {"200"}:
            ((media, body),) = responses[status]["content"].items()
            assert media == "application/problem+json"
            assert Problem.model_validate(body["example"]).status == int(status)


def test_examples_are_valid_responses(contract, offline_app):
    """Validated against the models that produce real responses. Values are checked elsewhere."""
    routes = {route.name: route for route in api_routes(offline_app).values()}
    for operation, example in EXAMPLES.items():
        adapter = TypeAdapter(routes[operation].response_model)
        parsed = adapter.validate_python(example["response"])
        assert adapter.dump_python(parsed, mode="json") == example["response"]
    assert set(EXAMPLES) == {
        item["get"]["operationId"] for p, item in contract["paths"].items() if p.startswith("/api/")
    }


def test_typescript_accepts_the_examples_and_rejects_wrong_shapes(tmp_path):
    """Uses the compiler that the frontend already has."""
    if not TSC.exists() or not shutil.which("node"):
        pytest.skip("needs node and the frontend's packages")
    shutil.copy(REPOSITORY / "docs" / "api" / "twinops-api.ts", tmp_path)
    lines = ["import type { Api, Campus, Problem } from './twinops-api'"]
    for name, example in EXAMPLES.items():
        body = json.dumps(example["response"])
        lines.append(f"export const {name}: Api['{name}']['response'] = {body}")
    campus = EXAMPLES["get_campus"]["response"]["data"]
    wrong = [campus | {"status": "closed"}, campus | {"extra": 1}, campus | {"timezone": None}]
    wrong.append({key: campus[key] for key in campus if key != "timezone"})
    for index, value in enumerate(wrong):
        lines += ["// @ts-expect-error", f"export const w{index}: Campus = {json.dumps(value)}"]
    (tmp_path / "check.ts").write_text("\n".join(lines), encoding="utf-8")
    command = ["node", str(TSC), "--noEmit", "--strict", "--module", "ESNext"]
    command += ["--moduleResolution", "Bundler", "check.ts"]
    done = subprocess.run(command, cwd=tmp_path, capture_output=True, text=True, timeout=120)
    assert done.returncode == 0, done.stdout


def test_documentation_is_served_only_when_asked(make_settings, contract):
    with local_client(create_app(make_settings(api_docs=True))) as client:
        assert client.get("/openapi.json").json() == contract
        assert client.get("/docs").status_code == 200
        assert client.get("/redoc").status_code == 404
