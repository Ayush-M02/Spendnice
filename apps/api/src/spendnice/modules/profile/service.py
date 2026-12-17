"""Use cases for profiles."""

import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from spendnice.core.dates import local_date
from spendnice.core.errors import NotFoundError
from spendnice.core.logging import get_logger
from spendnice.modules.profile import repository
from spendnice.modules.profile.schemas import ProfileDetails, ProfileUpdate

log = get_logger(__name__)


def create_profile(session: AsyncSession, user_id: uuid.UUID, *, full_name: str) -> None:
    """Add a new user's profile in the caller's transaction."""
    repository.add_profile(session, user_id, full_name=full_name)


async def get_profile(session: AsyncSession, user_id: uuid.UUID) -> ProfileDetails:
    """Return the user's details."""
    async with session.begin():
        return await _read(session, user_id)


async def update_profile(
    session: AsyncSession, user_id: uuid.UUID, request: ProfileUpdate
) -> ProfileDetails:
    """Save the fields that were sent and return the result."""
    changes = request.model_dump(exclude_unset=True)
    async with session.begin():
        if changes:
            await repository.update_profile(session, user_id, changes)
        details = await _read(session, user_id)
    log.info("profile.updated", fields=sorted(changes))
    return details


async def _read(session: AsyncSession, user_id: uuid.UUID) -> ProfileDetails:
    profile = await repository.find_profile(session, user_id)
    if profile is None:
        raise NotFoundError("user has no profile")
    return ProfileDetails(
        full_name=profile.full_name,
        phone=profile.phone,
        city=profile.city,
        household_type=profile.household_type,
        timezone=profile.timezone,
        member_since=local_date(profile.created_at, profile),
    )
