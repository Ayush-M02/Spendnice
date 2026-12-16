"""Queries for profiles."""

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from spendnice.modules.profile.models import Profile


def add_profile(session: AsyncSession, user_id: uuid.UUID, *, full_name: str) -> None:
    session.add(Profile(user_id=user_id, full_name=full_name))


async def find_full_name(session: AsyncSession, user_id: uuid.UUID) -> str | None:
    return await session.scalar(select(Profile.full_name).where(Profile.user_id == user_id))
