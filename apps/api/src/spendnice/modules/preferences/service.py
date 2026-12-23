"""Use cases for preferences."""

import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from spendnice.core.errors import NotFoundError
from spendnice.core.live_sync import notify_user_changed
from spendnice.core.logging import get_logger
from spendnice.modules.preferences import repository
from spendnice.modules.preferences.schemas import PreferencesDetails, PreferencesUpdate

log = get_logger(__name__)


def create_default_preferences(session: AsyncSession, user_id: uuid.UUID) -> None:
    """Add a new user's preferences in the caller's transaction."""
    repository.add_preferences(session, user_id)


async def get_preferences(session: AsyncSession, user_id: uuid.UUID) -> PreferencesDetails:
    """Return the user's preferences."""
    async with session.begin():
        return await read_preferences(session, user_id)


async def update_preferences(
    session: AsyncSession, user_id: uuid.UUID, request: PreferencesUpdate
) -> PreferencesDetails:
    """Save the fields that were sent and return the result."""
    changes = request.model_dump(exclude_unset=True)
    async with session.begin():
        if changes:
            await repository.update_preferences(session, user_id, changes)
            await notify_user_changed(session, user_id)
        details = await read_preferences(session, user_id)
    log.info("preferences.updated", fields=sorted(changes))
    return details


async def read_preferences(session: AsyncSession, user_id: uuid.UUID) -> PreferencesDetails:
    """Return the preferences inside the caller's database transaction."""
    preferences = await repository.find_preferences(session, user_id)
    if preferences is None:
        raise NotFoundError("user has no preferences")
    return PreferencesDetails.model_validate(preferences)
