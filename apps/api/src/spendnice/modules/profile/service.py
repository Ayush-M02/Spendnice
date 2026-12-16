"""Use cases for profiles."""

import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from spendnice.core.errors import NotFoundError
from spendnice.modules.profile import repository


def create_profile(session: AsyncSession, user_id: uuid.UUID, *, full_name: str) -> None:
    """Add a new user's profile in the caller's transaction."""
    repository.add_profile(session, user_id, full_name=full_name)


async def get_full_name(session: AsyncSession, user_id: uuid.UUID) -> str:
    """Return the user's name."""
    full_name = await repository.find_full_name(session, user_id)
    if full_name is None:
        raise NotFoundError("user has no profile")
    return full_name
