"""Builds the application. There is no module-level app, so it cannot start unconfigured."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from functools import partial

from fastapi import FastAPI
from starlette.middleware.cors import CORSMiddleware

from app.config import Settings
from app.db import Database
from app.errors import register_error_handlers
from app.middleware import GuardMiddleware, RequestContextMiddleware
from app.modules.alerts.routes import router as alerts_router
from app.modules.assets.routes import router as assets_router
from app.modules.energy.routes import router as energy_router
from app.modules.organizations.routes import router as organizations_router
from app.modules.system.routes import LIVE_PATH
from app.modules.system.routes import router as system_router
from app.modules.twin.geometry import load_site_plans
from app.modules.twin.routes import router as twin_router
from app.openapi import DESCRIPTION, VERSION, describe, operation_id


def create_app(settings: Settings) -> FastAPI:
    load_site_plans()  # a broken file stops the start, not a later request
    database = Database(settings)  # lazy: no connection is opened until it is needed

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        yield
        database.dispose()

    app = FastAPI(
        title="TwinOps AI",
        version=VERSION,
        description=DESCRIPTION,
        lifespan=lifespan,
        docs_url="/docs" if settings.api_docs else None,
        openapi_url="/openapi.json" if settings.api_docs else None,
        redoc_url=None,
        swagger_ui_oauth2_redirect_url=None,
        generate_unique_id_function=operation_id,
    )
    app.openapi = partial(describe, app)  # type: ignore[method-assign]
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
    for router in (organizations_router, assets_router, twin_router, energy_router, alerts_router):
        app.include_router(router)
    return app
