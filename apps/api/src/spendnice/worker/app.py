"""Worker entry point: `procrastinate --app=spendnice.worker.app.app worker`."""

from spendnice.core.config import get_settings
from spendnice.core.db import Database
from spendnice.core.logging import configure_logging
from spendnice.core.mailer import Mailer
from spendnice.core.storage import Storage
from spendnice.core.tasks import TaskResources
from spendnice.worker.factory import build_task_app

_settings = get_settings()
configure_logging(_settings, service="worker")
app = build_task_app(
    _settings,
    TaskResources(
        session_factory=Database(str(_settings.database_url)).session_factory,
        mailer=Mailer(_settings),
        app_origin=_settings.app_origin,
        key_ring=_settings.key_ring,
        open_storage=lambda: Storage.connect(_settings),
    ),
)
