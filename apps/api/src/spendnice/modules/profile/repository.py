"""Queries for profiles."""

import uuid
from typing import Any

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from spendnice.modules.profile.models import Profile


def add_profile(session: AsyncSession, user_id: uuid.UUID, *, full_name: str) -> None:
    session.add(Profile(user_id=user_id, full_name=full_name))


async def find_profile(session: AsyncSession, user_id: uuid.UUID) -> Profile | None:
    return await session.scalar(select(Profile).where(Profile.user_id == user_id))


async def swap_photo(session: AsyncSession, user_id: uuid.UUID, key: str | None) -> str | None:
    """Set the photo's storage key and return the one it replaced."""
    old = await session.scalar(
        select(Profile.photo_key).where(Profile.user_id == user_id).with_for_update()
    )
    await session.execute(update(Profile).where(Profile.user_id == user_id).values(photo_key=key))
    return old


async def find_photo_key(session: AsyncSession, user_id: uuid.UUID) -> str | None:
    return await session.scalar(select(Profile.photo_key).where(Profile.user_id == user_id))


async def update_profile(
    session: AsyncSession,
    user_id: uuid.UUID,
    changes: dict[str, Any],  # `Any`: columns of different types
) -> None:
    await session.execute(update(Profile).where(Profile.user_id == user_id).values(changes))
