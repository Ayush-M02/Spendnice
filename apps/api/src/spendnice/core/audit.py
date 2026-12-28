"""Append-only record of security events (SECURITY.md §12)."""

import uuid
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy import String, delete, func, select
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Mapped, mapped_column

from spendnice.core.crypto import keyed_hash
from spendnice.core.db import SessionFactory
from spendnice.core.limits import MAX_USER_AGENT_CHARS
from spendnice.core.logging import get_logger
from spendnice.core.rate_limit import by_ip
from spendnice.db.base import Base, UuidPrimaryKey

log = get_logger(__name__)

AUDIT_RETENTION = timedelta(days=365)


class AuditEvent(UuidPrimaryKey, Base):
    """A database trigger refuses updates. Rows leave only when they reach the retention age."""

    __tablename__ = "audit_events"

    # No foreign key: the record must outlive a deleted account.
    user_id: Mapped[uuid.UUID | None] = mapped_column(index=True)
    event: Mapped[str] = mapped_column(String(60))
    ip_hash: Mapped[str] = mapped_column(String(64))
    user_agent: Mapped[str] = mapped_column(String(MAX_USER_AGENT_CHARS))
    # `metadata` is taken by SQLAlchemy.
    details: Mapped[dict[str, str | int]] = mapped_column("metadata", JSONB)
    created_at: Mapped[datetime] = mapped_column(server_default=func.now(), index=True)


@dataclass(frozen=True, slots=True)
class ClientInfo:
    """Where a request came from, without the address itself."""

    ip_hash: str
    user_agent: str


def get_client_info(request: Request) -> ClientInfo:
    """Describe the caller for sessions and audit events."""
    agent = "".join(char for char in request.headers.get("user-agent", "") if char.isprintable())
    return ClientInfo(
        ip_hash=keyed_hash(request.app.state.hash_key, by_ip(request)),
        user_agent=agent[:MAX_USER_AGENT_CHARS],
    )


Client = Annotated[ClientInfo, Depends(get_client_info)]


async def find_users_with_event(
    session_factory: SessionFactory, event: str, *, since: datetime
) -> list[uuid.UUID]:
    """Return the users an event was recorded for since then, each once."""
    async with session_factory() as session, session.begin():
        rows = await session.scalars(
            select(AuditEvent.user_id)
            .where(
                AuditEvent.event == event,
                AuditEvent.created_at >= since,
                AuditEvent.user_id.is_not(None),
            )
            .distinct()
        )
        return [user_id for user_id in rows if user_id is not None]


@dataclass(frozen=True, slots=True)
class SecurityEvent:
    """One of the user's audit events, for Export my data: what happened, and when."""

    event: str
    created_at: datetime


async def list_user_events(session: AsyncSession, user_id: uuid.UUID) -> list[SecurityEvent]:
    """Return the user's audit events, oldest first."""
    async with session.begin():
        rows = await session.execute(
            select(AuditEvent.event, AuditEvent.created_at)
            .where(AuditEvent.user_id == user_id)
            .order_by(AuditEvent.created_at)
        )
        return [SecurityEvent(event, created_at) for event, created_at in rows]


def record_audit_event(
    session: AsyncSession,
    event: str,
    *,
    client: ClientInfo,
    user_id: uuid.UUID | None = None,
    details: Mapping[str, str | int] | None = None,
) -> None:
    """Add an event to the caller's transaction, and log it. `details`: ids and counts only."""
    session.add(
        AuditEvent(
            event=event,
            user_id=user_id,
            ip_hash=client.ip_hash,
            user_agent=client.user_agent,
            details=dict(details or {}),
        )
    )
    log.info(event, user_id=None if user_id is None else str(user_id))


async def purge_old_audit_events(session_factory: SessionFactory, *, now: datetime) -> int:
    """Delete events past the retention age and return how many went."""
    async with session_factory() as session, session.begin():
        deleted = await session.scalars(
            delete(AuditEvent)
            .where(AuditEvent.created_at < now - AUDIT_RETENTION)
            .returning(AuditEvent.id)
        )
        return len(deleted.all())
