"""Health endpoints. They expose no tenant data and no configuration values."""

from typing import Literal

from fastapi import APIRouter, Request
from pydantic import BaseModel

from app.modules.system.service import check_readiness
from app.schemas import Envelope

LIVE_PATH = "/health/live"
router = APIRouter(tags=["system"])


class Liveness(BaseModel):
    status: Literal["alive"] = "alive"


class Readiness(BaseModel):
    status: Literal["ready"] = "ready"
    database: Literal["ok"] = "ok"
    migrations: Literal["current"] = "current"


@router.get(LIVE_PATH)
async def live() -> Envelope[Liveness]:
    """Runs on the event loop and touches nothing else, so a database outage cannot fail it."""
    return Envelope(data=Liveness())


@router.get("/health/ready")
def ready(request: Request) -> Envelope[Readiness]:
    """A plain function, so FastAPI runs the blocking database call in a worker thread."""
    check_readiness(request.app.state.database)
    return Envelope(data=Readiness())
