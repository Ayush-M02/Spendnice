"""Scheduled housekeeping."""

from spendnice.core.dates import utc_now
from spendnice.core.logging import get_logger
from spendnice.core.rate_limit import purge_expired_windows
from spendnice.core.tasks import TaskArgs, TaskResources, task_with_context

log = get_logger(__name__)


class NoArgs(TaskArgs):
    """For tasks that take nothing."""


@task_with_context("rate_limits.purge", NoArgs, cron="17 * * * *")
async def purge_rate_limits(_: NoArgs, resources: TaskResources) -> None:
    """Drop rate-limit windows that no longer affect any limit."""
    deleted = await purge_expired_windows(resources.database.session_factory, now=utc_now())
    log.info("rate_limits.purged", deleted=deleted)
