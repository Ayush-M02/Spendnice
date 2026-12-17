"""The signed-in user's personal details. Their email comes from `/auth/me`."""

from fastapi import APIRouter

from spendnice.core.db import DbSession
from spendnice.modules.auth import CurrentUser, SignedIn, WriteLimit
from spendnice.modules.profile import service
from spendnice.modules.profile.schemas import ProfileDetails, ProfileUpdate

router = APIRouter(prefix="/profile", tags=["profile"], dependencies=[SignedIn])


@router.get("", operation_id="profile_get")
async def get_profile(user: CurrentUser, session: DbSession) -> ProfileDetails:
    """Return the user's details."""
    return await service.get_profile(session, user.id)


@router.patch("", operation_id="profile_update", dependencies=[WriteLimit])
async def update_profile(
    body: ProfileUpdate, user: CurrentUser, session: DbSession
) -> ProfileDetails:
    """Change the fields that are sent."""
    return await service.update_profile(session, user.id, body)
