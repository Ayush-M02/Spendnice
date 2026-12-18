"""Public routes: no session needed (SECURITY.md §1)."""

from fastapi import APIRouter, Request

from spendnice.modules.system import service
from spendnice.modules.system.schemas import HealthStatus, PublicConfig

router = APIRouter(tags=["system"])


@router.get("/health", operation_id="system_health")
async def health() -> HealthStatus:
    """Say the process is up."""
    return HealthStatus(status="ok")


@router.get("/health/ready", operation_id="system_ready")
async def ready(request: Request) -> HealthStatus:
    """Say the API can serve requests, including reaching the database."""
    await service.check_ready(request.app.state.database)
    return HealthStatus(status="ok")


@router.get("/config", operation_id="system_config")
async def config(request: Request) -> PublicConfig:
    """Return limits the web shows as hints, and which ways to sign in are on."""
    return service.public_config(google_sign_in=request.app.state.google is not None)
