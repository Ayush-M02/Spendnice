"""Deleting a deleted account's files, which the database cascade cannot reach."""

import uuid
from datetime import timedelta

from spendnice.core.audit import find_users_with_event
from spendnice.core.dates import utc_now
from spendnice.core.logging import get_logger
from spendnice.core.storage import Storage
from spendnice.core.tasks import TaskArgs, TaskResources, task_with_context
from spendnice.modules import profile, transactions

log = get_logger(__name__)

ACCOUNT_DELETED = "account.deleted"
# Covers a job that was never queued (a crash just after the commit) or that ran out of
# retries, and a file that finished uploading after the job ran. SECURITY.md §10 allows 24 h.
SWEEP_LOOKBACK = timedelta(days=2)


class AccountFilesArgs(TaskArgs):
    user_id: uuid.UUID


class NoArgs(TaskArgs):
    """For the scheduled sweep."""


async def delete_files(storage: Storage, user_id: uuid.UUID) -> None:
    """Delete every receipt and photo the account had. Raises, for a retry, if any stays."""
    receipts = await transactions.delete_all_receipts(storage, user_id)
    photos = await profile.delete_all_photos(storage, user_id)
    log.info("account.files_deleted", receipts=receipts, photos=photos)


@task_with_context("account.delete_files", AccountFilesArgs)
async def delete_account_files(args: AccountFilesArgs, resources: TaskResources) -> None:
    """Delete a just-deleted account's files."""
    async with resources.open_storage() as storage:
        await delete_files(storage, args.user_id)


@task_with_context("account.sweep_files", NoArgs, cron="57 3 * * *")
async def sweep_deleted_account_files(_: NoArgs, resources: TaskResources) -> None:
    """Delete again the files of every account deleted in the last two days."""
    user_ids = await find_users_with_event(
        resources.session_factory, ACCOUNT_DELETED, since=utc_now() - SWEEP_LOOKBACK
    )
    async with resources.open_storage() as storage:
        for user_id in user_ids:
            await delete_files(storage, user_id)
    log.info("account.files_swept", accounts=len(user_ids))
