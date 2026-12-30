"""Use cases for profiles."""

import asyncio
import io
import uuid
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from datetime import date

from sqlalchemy.ext.asyncio import AsyncSession

from spendnice.core.dates import local_date, today_for
from spendnice.core.errors import NotFoundError, RateLimitError
from spendnice.core.limits import MAX_PROFILE_PHOTO_BYTES, PHOTO_WAIT_SECONDS
from spendnice.core.live_sync import notify_user_changed
from spendnice.core.logging import get_logger
from spendnice.core.storage import Storage, delete_unused
from spendnice.core.uploads import received_file
from spendnice.core.urls import API_PREFIX
from spendnice.modules.profile import repository
from spendnice.modules.profile.models import Profile
from spendnice.modules.profile.photo import PHOTO_CONTENT_TYPE, prepare_photo
from spendnice.modules.profile.schemas import ProfileDetails, ProfileRecord, ProfileUpdate

log = get_logger(__name__)

PHOTO_PATH = f"{API_PREFIX}/profile/photo"
# One photo at a time in each process: a large one needs hundreds of MB while it is decoded.
_PHOTO_SLOT = asyncio.Semaphore(1)


@asynccontextmanager
async def _photo_slot() -> AsyncIterator[None]:
    try:
        async with asyncio.timeout(PHOTO_WAIT_SECONDS):
            await _PHOTO_SLOT.acquire()
    except TimeoutError as exc:
        raise RateLimitError("photo slot busy", retry_after=PHOTO_WAIT_SECONDS) from exc
    try:
        yield
    finally:
        _PHOTO_SLOT.release()


def create_profile(session: AsyncSession, user_id: uuid.UUID, *, full_name: str) -> None:
    """Add a new user's profile in the caller's transaction."""
    repository.add_profile(session, user_id, full_name=full_name)


async def get_profile(session: AsyncSession, user_id: uuid.UUID) -> ProfileDetails:
    """Return the user's details."""
    async with session.begin():
        return await _read(session, user_id)


async def today_for_user(session: AsyncSession, user_id: uuid.UUID) -> date:
    """Return today's date where the user lives, inside the caller's transaction."""
    profile = await repository.find_profile(session, user_id)
    if profile is None:
        raise NotFoundError("user has no profile")
    return today_for(profile)


async def update_profile(
    session: AsyncSession, user_id: uuid.UUID, request: ProfileUpdate
) -> ProfileDetails:
    """Save the fields that were sent and return the result."""
    changes = request.model_dump(exclude_unset=True)
    async with session.begin():
        if changes:
            await repository.update_profile(session, user_id, changes)
            await notify_user_changed(session, user_id)
        details = await _read(session, user_id)
    log.info("profile.updated", fields=sorted(changes))
    return details


async def replace_photo(
    session: AsyncSession,
    storage: Storage,
    user_id: uuid.UUID,
    body: AsyncIterator[bytes],
    *,
    recheck: Callable[[], Awaitable[object]],
) -> ProfileDetails:
    """Save a new photo from an upload, and delete the one it replaces."""
    async with received_file(body, max_bytes=MAX_PROFILE_PHOTO_BYTES) as file, _photo_slot():
        photo = await asyncio.to_thread(prepare_photo, file)
    # A new key every time, so a cached old photo can never stand in for this one.
    key = f"{photos_prefix(user_id)}{uuid.uuid4()}"
    await storage.put_private(key, io.BytesIO(photo), content_type=PHOTO_CONTENT_TYPE)
    saved = False
    try:
        # The upload may have outlasted the session, such as through a password reset.
        await recheck()
        async with session.begin():
            old_key = await repository.swap_photo(session, user_id, key)
            await notify_user_changed(session, user_id)
            details = await _read(session, user_id)
        saved = True
    finally:
        if not saved:
            await delete_unused(storage, key, event="profile.unused_photo_not_deleted")
    log.info("profile.photo_changed")
    await delete_unused(storage, old_key, event="profile.old_photo_not_deleted")
    return details


def photos_prefix(user_id: uuid.UUID) -> str:
    """Where the user's photos are stored: every key starts with this."""
    return f"profile-photos/{user_id}/"


async def delete_all_photos(storage: Storage, user_id: uuid.UUID) -> int:
    """Delete every photo file of a deleted account, including one still uploading."""
    return await storage.delete_prefix(photos_prefix(user_id))


async def remove_photo(session: AsyncSession, storage: Storage, user_id: uuid.UUID) -> None:
    """Delete the photo, if there is one. Safe to repeat."""
    async with session.begin():
        old_key = await repository.swap_photo(session, user_id, None)
        if old_key is not None:
            await notify_user_changed(session, user_id)
    if old_key is not None:
        log.info("profile.photo_removed")
    await delete_unused(storage, old_key, event="profile.old_photo_not_deleted")


async def open_photo(
    session: AsyncSession, storage: Storage, user_id: uuid.UUID
) -> AsyncIterator[bytes]:
    """Return the photo's bytes as they stream from storage."""
    async with session.begin():
        key = await repository.find_photo_key(session, user_id)
    if key is None:
        raise NotFoundError("no profile photo")
    return storage.open_stream(key)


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
        photo_url=_photo_url(profile),
        member_since=local_date(profile.created_at, profile),
    )


def _photo_url(profile: Profile) -> str | None:
    if profile.photo_key is None:
        return None
    return f"{PHOTO_PATH}?v={profile.photo_key.rsplit('/', 1)[-1]}"


async def profile_record(session: AsyncSession, user_id: uuid.UUID) -> ProfileRecord:
    """Return the profile for Export my data."""
    async with session.begin():
        details = await _read(session, user_id)
    fields = details.model_dump(exclude={"photo_url"})
    return ProfileRecord(**fields, has_photo=details.photo_url is not None)
