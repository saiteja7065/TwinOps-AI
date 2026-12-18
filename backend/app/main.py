"""Builds the application. There is no module-level app, so it cannot start unconfigured."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from starlette.middleware.cors import CORSMiddleware

from app.config import Settings
from app.db import Database
from app.errors import register_error_handlers
from app.middleware import GuardMiddleware, RequestContextMiddleware
from app.modules.system.routes import LIVE_PATH
from app.modules.system.routes import router as system_router


def create_app(settings: Settings) -> FastAPI:
    database = Database(settings)  # lazy: no connection is opened until it is needed

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        yield
        database.dispose()

    app = FastAPI(
        title="TwinOps AI", lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None
    )
    app.state.settings = settings
    app.state.database = database

    # The last one added runs first: context -> CORS -> guard -> routes.
    app.add_middleware(
        GuardMiddleware,
        max_concurrent=settings.max_concurrent_requests,
        always_allow=LIVE_PATH,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(settings.cors_origins),
        allow_methods=["GET"],
        allow_headers=["X-Request-ID"],
        expose_headers=["X-Request-ID"],
        allow_credentials=False,
    )
    app.add_middleware(RequestContextMiddleware, secrets=(settings.db_password.get_secret_value(),))

    register_error_handlers(app)
    app.include_router(system_router)
    return app
