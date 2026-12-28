"""Delete my account (PRODUCT_SPEC.md §7, SECURITY.md §10)."""

from sqlalchemy.ext.asyncio import AsyncSession

from spendnice.core.audit import ClientInfo, record_audit_event
from spendnice.core.live_sync import notify_user_changed
from spendnice.core.rate_limit import Limit, RateLimiter
from spendnice.core.tasks import TaskQueue
from spendnice.modules.account.schemas import DeleteAccountRequest
from spendnice.modules.account.tasks import ACCOUNT_DELETED, AccountFilesArgs, delete_account_files
from spendnice.modules.auth import SignedInUser, delete_user, require_current_password

DELETE_PER_USER = Limit("delete_account.user", max_hits=5, window_seconds=15 * 60)


async def delete_account(
    session: AsyncSession,
    current_user: SignedInUser,
    request: DeleteAccountRequest,
    *,
    limiter: RateLimiter,
    queue: TaskQueue,
    client: ClientInfo,
) -> None:
    """Delete the account and its data now, and queue the deletion of its files.

    The audit event keeps only the user's id, which outlives the account (DATA_MODEL.md).
    """
    await limiter.hit(DELETE_PER_USER, str(current_user.id))
    password_hash = await require_current_password(
        session, current_user.id, request.current_password
    )
    async with session.begin():
        await delete_user(session, current_user.id, password_hash=password_hash)
        record_audit_event(session, ACCOUNT_DELETED, client=client, user_id=current_user.id)
        # Other devices refetch, are told the session is gone, and go to sign-in.
        await notify_user_changed(session, current_user.id)
    await queue.defer(delete_account_files, AccountFilesArgs(user_id=current_user.id))
