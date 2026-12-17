"""Use cases for preferences."""

import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from spendnice.core.errors import NotFoundError
from spendnice.modules.preferences import repository
from spendnice.modules.preferences.models import Theme


def create_default_preferences(session: AsyncSession, user_id: uuid.UUID) -> None:
    """Add a new user's preferences in the caller's transaction."""
    repository.add_preferences(session, user_id)


async def get_theme(session: AsyncSession, user_id: uuid.UUID) -> Theme:
    """Return the user's chosen theme."""
    theme = await repository.find_theme(session, user_id)
    if theme is None:
        raise NotFoundError("user has no preferences")
    return theme
