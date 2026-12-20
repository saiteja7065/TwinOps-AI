"""The published contract: FastAPI's own schema, plus our error body and checked examples.

FastAPI describes its default 422 body, which this API never sends, so that is replaced.
"""

import json
from http import HTTPStatus
from pathlib import Path
from typing import Any

from fastapi import FastAPI
from fastapi.openapi.utils import get_openapi
from fastapi.routing import APIRoute

from app.schemas import Problem

VERSION = "1.0.0"
DESCRIPTION = (
    "Read-only API of the TwinOps AI prototype. It serves synthetic data on this computer only."
    " The server's own settings decide the identity and organization, so there is nothing to"
    " send. This is not authentication."
)
# Real responses for the sample data. A test requests each one again and compares.
EXAMPLES: dict[str, Any] = json.loads(
    Path(__file__).with_name("openapi_examples.json").read_text("utf-8")
)
ERRORS = {
    400: ("BODY_NOT_SUPPORTED", "This API accepts no body"),
    401: ("IDENTITY_REQUIRED", "No identity is configured"),
    403: ("CAPABILITY_REQUIRED", "This identity may not read this resource"),
    404: ("RESOURCE_NOT_FOUND", "Resource not found"),
    422: ("VALIDATION_ERROR", "The request is not valid"),
    429: ("TOO_MANY_REQUESTS", "Try again shortly"),
    500: ("INTERNAL_ERROR", "An unexpected error occurred"),
    503: ("DATABASE_UNAVAILABLE", "The database is temporarily unavailable"),
}


def possible_errors(path: str) -> list[int]:
    if path == "/health/live":  # no database and no limit on concurrent requests
        return [400, 500]
    if path == "/health/ready":
        return [400, 429, 500, 503]
    by_id = "{" in path or path.endswith("/alerts")  # its filters name a campus or building
    return [status for status in ERRORS if status != 404 or by_id]


def error_response(status: int, path: str) -> dict[str, Any]:
    code, detail = ERRORS[status]
    example: dict[str, Any] = {
        "type": "about:blank",
        "title": HTTPStatus(status).phrase,
        "status": status,
        "detail": detail,
        "code": code,
        "request_id": "example-request-id",
        "instance": path,
    }
    if status == 422:
        example["errors"] = [{"field": "query", "code": "extra_forbidden"}]
    schema = {"$ref": "#/components/schemas/Problem"}
    return {
        "description": HTTPStatus(status).phrase,
        "content": {"application/problem+json": {"schema": schema, "example": example}},
    }


def describe(app: FastAPI) -> dict[str, Any]:
    if app.openapi_schema:
        return app.openapi_schema
    document = get_openapi(
        title=app.title,
        version=app.version,
        description=app.description,
        routes=app.routes,
        servers=[{"url": "http://127.0.0.1:8000", "description": "This computer only"}],
    )
    schemas = document["components"]["schemas"]
    for replaced in ("HTTPValidationError", "ValidationError"):
        schemas.pop(replaced, None)
    problem = Problem.model_json_schema(ref_template="#/components/schemas/{model}")
    schemas.update(problem.pop("$defs") | {"Problem": problem})

    for path, item in document["paths"].items():
        operation = item["get"]
        responses = operation["responses"]
        responses.pop("422", None)
        responses.update({str(s): error_response(s, path) for s in possible_errors(path)})
        if example := EXAMPLES.get(operation["operationId"]):
            responses["200"]["content"]["application/json"]["example"] = example["response"]
            for parameter in operation.get("parameters", []):
                if parameter["name"] in example["parameters"]:
                    parameter["example"] = example["parameters"][parameter["name"]]
    app.openapi_schema = document
    return document


def operation_id(route: APIRoute) -> str:
    """The function name, which is unique and reads well in generated code."""
    return route.name
