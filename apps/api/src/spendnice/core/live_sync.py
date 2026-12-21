"""Tell a user's other devices that something changed (ARCHITECTURE.md §6.5)."""

import uuid
from typing import Final

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

USER_CHANGED_CHANNEL: Final = "user_changed"


async def notify_user_changed(session: AsyncSession, user_id: uuid.UUID) -> None:
    """Signal that this user's data or sessions changed, in the caller's transaction.

    Postgres delivers it only if the transaction commits, and once however often it is called.
    """
    await session.execute(select(func.pg_notify(USER_CHANGED_CHANNEL, str(user_id))))
