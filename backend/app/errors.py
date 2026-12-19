"""Every failure becomes the same safe application/problem+json body."""

import logging
from http import HTTPStatus

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import InterfaceError, OperationalError
from sqlalchemy.exc import TimeoutError as PoolTimeoutError
from starlette.exceptions import HTTPException
from starlette.types import Scope

from app.logs import request_id_var
from app.schemas import FieldError, Problem

logger = logging.getLogger("app.errors")

MAX_FIELD_ERRORS = 20
HTTP_CODES = {404: "RESOURCE_NOT_FOUND", 405: "METHOD_NOT_ALLOWED"}


class ApiError(Exception):
    """An expected failure. The detail is shown to clients, so it must be safe."""

    def __init__(self, status: int, code: str, detail: str) -> None:
        super().__init__(code)
        self.status, self.code, self.detail = status, code, detail


def unsafe_database() -> ApiError:
    detail = "The database does not match the expected baseline"
    return ApiError(503, "DATABASE_BASELINE_INVALID", detail)


def not_found() -> ApiError:
    """Also used for another organization's resource, so the two cannot be told apart."""
    return ApiError(404, "RESOURCE_NOT_FOUND", "Resource not found")


def route_template(scope: Scope) -> str | None:
    """The declared route, such as /buildings/{id}, never the raw path a client sent."""
    return getattr(scope.get("route"), "path", None)


def problem(
    scope: Scope,
    status: int,
    code: str,
    detail: str,
    *,
    errors: list[FieldError] | None = None,
    headers: dict[str, str] | None = None,
) -> JSONResponse:
    body = Problem(
        title=HTTPStatus(status).phrase,
        status=status,
        detail=detail,
        code=code,
        request_id=request_id_var.get(),
        instance=route_template(scope),
        errors=errors,
    ).model_dump(exclude_none=True)
    return JSONResponse(body, status, headers, media_type="application/problem+json")


async def _api_error(request: Request, exc: ApiError) -> JSONResponse:
    logger.warning("request failed", extra={"code": exc.code})
    return problem(request.scope, exc.status, exc.code, exc.detail)


async def _http_error(request: Request, exc: HTTPException) -> JSONResponse:
    code = HTTP_CODES.get(exc.status_code, "HTTP_ERROR")
    detail = HTTPStatus(exc.status_code).phrase
    return problem(
        request.scope, exc.status_code, code, detail, headers=dict(exc.headers or {}) or None
    )


async def _validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
    errors = []
    for error in exc.errors()[:MAX_FIELD_ERRORS]:
        # For unknown fields the last part of the location is text chosen by the client.
        location = error["loc"][:-1] if error["type"] == "extra_forbidden" else error["loc"]
        errors.append(FieldError(field=".".join(map(str, location)), code=error["type"]))
    return problem(
        request.scope, 422, "VALIDATION_ERROR", "The request is not valid", errors=errors
    )


async def _database_error(request: Request, exc: Exception) -> JSONResponse:
    logger.error("database unavailable", exc_info=exc, extra={"code": "DATABASE_UNAVAILABLE"})
    return problem(
        request.scope, 503, "DATABASE_UNAVAILABLE", "The database is temporarily unavailable"
    )


def register_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(ApiError, _api_error)  # type: ignore[arg-type]
    app.add_exception_handler(HTTPException, _http_error)  # type: ignore[arg-type]
    app.add_exception_handler(RequestValidationError, _validation_error)  # type: ignore[arg-type]
    for database_error in (OperationalError, InterfaceError, PoolTimeoutError):
        app.add_exception_handler(database_error, _database_error)
