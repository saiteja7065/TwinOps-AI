"""Request IDs, access logs and the limits applied before any route runs."""

import logging
import re
import time
import uuid

from starlette.datastructures import Headers, MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.errors import problem, route_template
from app.logs import request_id_var

access_logger = logging.getLogger("app.access")
error_logger = logging.getLogger("app.errors")

SAFE_REQUEST_ID = re.compile(r"[A-Za-z0-9_-]{8,64}")
LOCAL_HOSTS = {"127.0.0.1", "localhost"}


class RequestContextMiddleware:
    """Outermost layer: gives each request an ID, then records how it ended."""

    def __init__(self, app: ASGIApp, secrets: tuple[str, ...] = ()) -> None:
        self.app = app
        self.secrets = secrets

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        supplied = Headers(scope=scope).get("x-request-id", "")
        # An unsafe ID is replaced, so a client cannot inject text into logs or headers.
        safe = SAFE_REQUEST_ID.fullmatch(supplied) and not any(
            secret in supplied for secret in self.secrets
        )
        request_id = supplied if safe else uuid.uuid4().hex
        token = request_id_var.set(request_id)
        started = time.perf_counter()
        status = 500

        async def send_with_headers(message: Message) -> None:
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
                headers = MutableHeaders(scope=message)
                headers["X-Request-ID"] = request_id
                headers["X-Content-Type-Options"] = "nosniff"
                headers["Cache-Control"] = "no-store"
            await send(message)

        try:
            await self.app(scope, receive, send_with_headers)
        finally:
            access_logger.info(
                "request completed",
                extra={
                    "route": route_template(scope) or "unmatched",
                    "method": scope["method"],
                    "status": status,
                    "duration_ms": round((time.perf_counter() - started) * 1000, 1),
                },
            )
            request_id_var.reset(token)


class GuardMiddleware:
    """Inner layer: rejects unsuitable requests and hides unexpected exceptions."""

    def __init__(self, app: ASGIApp, max_concurrent: int, always_allow: str) -> None:
        self.app = app
        self.max_concurrent = max_concurrent
        self.always_allow = always_allow
        self.active = 0  # safe without a lock: only the single event loop changes it

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        headers = Headers(scope=scope)
        if headers.get("host", "").partition(":")[0] not in LOCAL_HOSTS:
            # Stops DNS rebinding, where a website points its own domain at 127.0.0.1.
            response = problem(scope, 400, "INVALID_HOST", "Unexpected Host header")
            await response(scope, receive, send)
            return
        if headers.get("content-length", "0") != "0" or "transfer-encoding" in headers:
            response = problem(scope, 400, "BODY_NOT_SUPPORTED", "This API accepts no body")
            await response(scope, receive, send)
            return
        # Liveness skips the cap: a busy process is still a live process.
        if scope["path"] == self.always_allow:
            await self._run(scope, receive, send)
            return
        if self.active >= self.max_concurrent:
            response = problem(
                scope, 429, "TOO_MANY_REQUESTS", "Try again shortly", headers={"Retry-After": "1"}
            )
            await response(scope, receive, send)
            return
        self.active += 1
        try:
            await self._run(scope, receive, send)
        finally:
            self.active -= 1

    async def _run(self, scope: Scope, receive: Receive, send: Send) -> None:
        started = False

        async def track(message: Message) -> None:
            nonlocal started
            started = True
            await send(message)

        try:
            await self.app(scope, receive, track)
        except Exception as exc:
            error_logger.error("unhandled error", exc_info=exc, extra={"code": "INTERNAL_ERROR"})
            if started:
                raise  # too late for a clean body, so let the server drop the connection
            response = problem(scope, 500, "INTERNAL_ERROR", "An unexpected error occurred")
            await response(scope, receive, send)
