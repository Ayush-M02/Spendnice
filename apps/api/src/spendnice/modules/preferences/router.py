"""The signed-in user's app preferences."""

from fastapi import APIRouter

from spendnice.core.db import DbSession
from spendnice.modules.auth import CurrentUser, ReadLimit, SignedIn, WriteLimit
from spendnice.modules.preferences import service
from spendnice.modules.preferences.schemas import PreferencesDetails, PreferencesUpdate

router = APIRouter(prefix="/preferences", tags=["preferences"], dependencies=[SignedIn])


@router.get("", operation_id="preferences_get", dependencies=[ReadLimit])
async def get_preferences(user: CurrentUser, session: DbSession) -> PreferencesDetails:
    """Return the user's preferences."""
    return await service.get_preferences(session, user.id)


@router.patch("", operation_id="preferences_update", dependencies=[WriteLimit])
async def update_preferences(
    body: PreferencesUpdate, user: CurrentUser, session: DbSession
) -> PreferencesDetails:
    """Change the fields that are sent."""
    return await service.update_preferences(session, user.id, body)
