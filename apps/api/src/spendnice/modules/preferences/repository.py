"""Queries for preferences."""

import uuid
from typing import Any

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from spendnice.modules.preferences.models import Preferences


def add_preferences(session: AsyncSession, user_id: uuid.UUID) -> None:
    session.add(Preferences(user_id=user_id))


async def find_preferences(session: AsyncSession, user_id: uuid.UUID) -> Preferences | None:
    return await session.scalar(select(Preferences).where(Preferences.user_id == user_id))


async def update_preferences(
    session: AsyncSession,
    user_id: uuid.UUID,
    changes: dict[str, Any],  # `Any`: columns of different types
) -> None:
    await session.execute(update(Preferences).where(Preferences.user_id == user_id).values(changes))
