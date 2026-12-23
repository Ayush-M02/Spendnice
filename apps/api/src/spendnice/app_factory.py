"""Assemble the FastAPI app. Importing this reads no environment, so tests can use it."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI
from starlette.middleware import Middleware

from spendnice.api import API_PREFIX, API_TITLE, API_VERSION, api_router
from spendnice.core import limits
from spendnice.core.breached_passwords import BreachedPasswords
from spendnice.core.config import Settings
from spendnice.core.csrf import CsrfMiddleware
from spendnice.core.db import Database
from spendnice.core.error_handlers import register_error_handlers
from spendnice.core.google import GoogleOidc
from spendnice.core.logging import configure_logging
from spendnice.core.middleware import (
    AccessLogMiddleware,
    BodyLimitMiddleware,
    ErrorBoundaryMiddleware,
    RequestIdMiddleware,
)
from spendnice.core.rate_limit import RateLimiter
from spendnice.core.storage import Storage
from spendnice.core.tasks import TaskQueue
from spendnice.modules import alerts, live
from spendnice.worker.factory import build_task_app

# Keep in step with the Caddyfile, which applies the same caps first.
BODY_LIMITS = {
    f"{API_PREFIX}/imports": limits.MAX_STATEMENT_BODY_BYTES,
    f"{API_PREFIX}/transactions/*/attachment": limits.MAX_ATTACHMENT_BODY_BYTES,
    f"{API_PREFIX}/profile/photo": limits.MAX_PROFILE_PHOTO_BODY_BYTES,
}


def create_app(settings: Settings) -> FastAPI:
    """Build the API: middleware, error handlers, routers and shared resources."""
    configure_logging(settings, service="api")

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        database = Database(str(settings.database_url))
        task_app = build_task_app(settings)
        live_hub = live.LiveHub()
        try:
            async with (
                Storage.connect(settings) as storage,
                task_app.open_async(),
                httpx.AsyncClient() as http_client,
                live.running_listener(str(settings.database_url), live_hub),
            ):
                app.state.app_origin = settings.app_origin
                app.state.live_hub = live_hub
                app.state.database = database
                app.state.session_factory = database.session_factory
                app.state.rate_limiter = RateLimiter(database.session_factory, settings.hash_key)
                app.state.hash_key = settings.hash_key
                app.state.key_ring = settings.key_ring
                app.state.google = (
                    GoogleOidc(
                        http_client,
                        client_id=settings.google_client_id,
                        client_secret=settings.google_client_secret,
                        app_origin=settings.app_origin,
                    )
                    if settings.google_client_id and settings.google_client_secret
                    else None
                )
                app.state.breached_passwords = BreachedPasswords(http_client)
                app.state.storage = storage
                app.state.task_queue = TaskQueue(task_app)
                app.state.write_watch = alerts.BudgetWatch()
                yield
        finally:
            await database.close()

    show_docs = not settings.is_production
    app = FastAPI(
        title=API_TITLE,
        version=API_VERSION,
        lifespan=lifespan,
        docs_url=f"{API_PREFIX}/docs" if show_docs else None,
        redoc_url=None,
        openapi_url=f"{API_PREFIX}/openapi.json" if show_docs else None,
        middleware=[
            Middleware(RequestIdMiddleware),
            Middleware(AccessLogMiddleware),
            Middleware(ErrorBoundaryMiddleware),
            Middleware(CsrfMiddleware, app_origin=settings.app_origin),
            Middleware(
                BodyLimitMiddleware,
                default_limit=limits.MAX_BODY_BYTES,
                limits_by_pattern=BODY_LIMITS,
            ),
        ],
    )
    register_error_handlers(app)
    app.include_router(api_router)
    return app
