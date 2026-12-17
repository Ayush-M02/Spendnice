"""Every module router, mounted under /api/v1."""

from fastapi import APIRouter

from spendnice.core.error_handlers import ErrorEnvelope
from spendnice.modules import account, auth, preferences, profile, system

API_TITLE = "Spendnice API"
API_VERSION = "1"
API_PREFIX = "/api/v1"

api_router = APIRouter(
    prefix=API_PREFIX,
    responses={
        "4XX": {"model": ErrorEnvelope, "description": "The request was refused"},
        "5XX": {"model": ErrorEnvelope, "description": "Something went wrong"},
    },
)
api_router.include_router(system.router)
api_router.include_router(auth.router)
api_router.include_router(account.router)
api_router.include_router(profile.router)
api_router.include_router(preferences.router)
