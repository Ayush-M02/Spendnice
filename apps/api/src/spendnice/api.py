"""Every module router, mounted under /api/v1."""

from fastapi import APIRouter

from spendnice.core.error_handlers import ErrorEnvelope
from spendnice.core.urls import API_PREFIX
from spendnice.modules import (
    account,
    alerts,
    auth,
    budgets,
    categories,
    emergency_fund,
    exports,
    live,
    preferences,
    profile,
    system,
    transactions,
    wallet,
)

API_TITLE = "Spendnice API"
API_VERSION = "1"

__all__ = ["API_PREFIX", "API_TITLE", "API_VERSION", "api_router"]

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
api_router.include_router(categories.router)
api_router.include_router(transactions.router)
api_router.include_router(transactions.attachments_router)
api_router.include_router(wallet.router)
api_router.include_router(budgets.router)
api_router.include_router(alerts.router)
api_router.include_router(emergency_fund.router)
api_router.include_router(exports.router)
api_router.include_router(live.router)
