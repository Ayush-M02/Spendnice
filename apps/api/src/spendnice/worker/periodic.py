"""Scheduled housekeeping."""

from dataclasses import asdict

from spendnice.core.audit import purge_old_audit_events
from spendnice.core.dates import utc_now
from spendnice.core.logging import get_logger
from spendnice.core.rate_limit import purge_expired_windows
from spendnice.core.tasks import TaskArgs, TaskResources, task_with_context
from spendnice.modules import auth, transactions

log = get_logger(__name__)


class NoArgs(TaskArgs):
    """For tasks that take nothing."""


@task_with_context("rate_limits.purge", NoArgs, cron="17 * * * *")
async def purge_rate_limits(_: NoArgs, resources: TaskResources) -> None:
    """Drop rate-limit windows that no longer affect any limit."""
    deleted = await purge_expired_windows(resources.session_factory, now=utc_now())
    log.info("rate_limits.purged", deleted=deleted)


@task_with_context("auth.purge", NoArgs, cron="27 * * * *")
async def purge_auth(_: NoArgs, resources: TaskResources) -> None:
    """Drop finished sessions, forgotten sign-in failures and old email links."""
    purged = await auth.purge_dead_rows(resources.session_factory, now=utc_now())
    log.info("auth.purged", **asdict(purged))


@task_with_context("audit_events.purge", NoArgs, cron="37 3 * * *")
async def purge_audit_events(_: NoArgs, resources: TaskResources) -> None:
    """Drop audit events past their retention age."""
    deleted = await purge_old_audit_events(resources.session_factory, now=utc_now())
    log.info("audit_events.purged", deleted=deleted)


@task_with_context("transactions.purge", NoArgs, cron="47 3 * * *")
async def purge_deleted_transactions(_: NoArgs, resources: TaskResources) -> None:
    """Drop transactions deleted longer ago than Undo allows."""
    async with resources.open_storage() as storage:
        deleted = await transactions.purge_deleted_transactions(
            resources.session_factory, storage, now=utc_now()
        )
    log.info("transactions.purged", deleted=deleted)
