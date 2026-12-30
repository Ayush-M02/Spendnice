"""The signed-in user's personal details. Their email comes from `/auth/me`."""

from collections.abc import AsyncIterator
from functools import partial

from fastapi import APIRouter, Depends, Request, status
from fastapi.responses import StreamingResponse

from spendnice.core.db import DbSession
from spendnice.core.rate_limit import Limit, Limiter
from spendnice.core.storage import Store
from spendnice.modules.auth import (
    CurrentUser,
    ReadLimit,
    SignedIn,
    WriteLimit,
    get_current_user,
)
from spendnice.modules.profile import service
from spendnice.modules.profile.photo import PHOTO_CONTENT_TYPE
from spendnice.modules.profile.schemas import ProfileDetails, ProfileUpdate

router = APIRouter(prefix="/profile", tags=["profile"], dependencies=[SignedIn])

PHOTOS_PER_USER = Limit("profile_photo.user", max_hits=10, window_seconds=60 * 60)

# The body is the image itself, read only after the session and limits are checked.
_IMAGE_BODY = {
    "requestBody": {
        "required": True,
        "content": {
            mime: {"schema": {"type": "string", "format": "binary"}}
            for mime in ("image/jpeg", "image/png", "image/webp")
        },
    }
}


async def limit_photo_uploads(user: CurrentUser, limiter: Limiter) -> None:
    await limiter.hit(PHOTOS_PER_USER, str(user.id))


@router.get("", operation_id="profile_get", dependencies=[ReadLimit])
async def get_profile(user: CurrentUser, session: DbSession) -> ProfileDetails:
    """Return the user's details."""
    return await service.get_profile(session, user.id)


@router.patch("", operation_id="profile_update", dependencies=[WriteLimit])
async def update_profile(
    body: ProfileUpdate, user: CurrentUser, session: DbSession
) -> ProfileDetails:
    """Change the fields that are sent."""
    return await service.update_profile(session, user.id, body)


@router.put(
    "/photo",
    operation_id="profile_photo_upload",
    dependencies=[WriteLimit, Depends(limit_photo_uploads)],
    openapi_extra=_IMAGE_BODY,
)
async def upload_photo(
    request: Request, user: CurrentUser, session: DbSession, storage: Store
) -> ProfileDetails:
    """Replace the photo with a JPEG, PNG or WebP of up to 2 MB, sent as the whole body."""
    return await service.replace_photo(
        session,
        storage,
        user.id,
        request.stream(),
        recheck=partial(get_current_user, request, session),
    )


@router.delete(
    "/photo",
    operation_id="profile_photo_remove",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[WriteLimit],
)
async def remove_photo(user: CurrentUser, session: DbSession, storage: Store) -> None:
    """Delete the photo. Safe to repeat."""
    await service.remove_photo(session, storage, user.id)


@router.get(
    "/photo",
    operation_id="profile_photo_get",
    response_class=StreamingResponse,
    responses={200: {"content": {PHOTO_CONTENT_TYPE: {}}}},
    dependencies=[ReadLimit],
)
async def get_photo(user: CurrentUser, session: DbSession, storage: Store) -> StreamingResponse:
    """Return the photo. Same origin, so pages can show it without a signed URL."""
    chunks: AsyncIterator[bytes] = await service.open_photo(session, storage, user.id)
    return StreamingResponse(chunks, media_type=PHOTO_CONTENT_TYPE)
