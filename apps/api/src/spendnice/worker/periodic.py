"""Scheduled housekeeping."""

from spendnice.core.audit import purge_old_audit_events
from spendnice.core.dates import utc_now
from spendnice.core.logging import get_logger
from spendnice.core.rate_limit import purge_expired_windows
from spendnice.core.tasks import TaskArgs, TaskResources, task_with_context
from spendnice.modules import auth

log = get_logger(__name__)


class NoArgs(TaskArgs):
    """For tasks that take nothing."""


@task_with_context("rate_limits.purge", NoArgs, cron="17 * * * *")
async def purge_rate_limits(_: NoArgs, resources: TaskResources) -> None:
    """Drop rate-limit windows that no longer affect any limit."""
    deleted = await purge_expired_windows(resources.database.session_factory, now=utc_now())
    log.info("rate_limits.purged", deleted=deleted)


@task_with_context("auth.purge", NoArgs, cron="27 * * * *")
async def purge_auth(_: NoArgs, resources: TaskResources) -> None:
    """Drop finished sessions and forgotten sign-in failures."""
    sessions, attempts = await auth.purge_dead_rows(
        resources.database.session_factory, now=utc_now()
    )
    log.info("auth.purged", sessions=sessions, attempts=attempts)


@task_with_context("audit_events.purge", NoArgs, cron="37 3 * * *")
async def purge_audit_events(_: NoArgs, resources: TaskResources) -> None:
    """Drop audit events past their retention age."""
    deleted = await purge_old_audit_events(resources.database.session_factory, now=utc_now())
    log.info("audit_events.purged", deleted=deleted)
