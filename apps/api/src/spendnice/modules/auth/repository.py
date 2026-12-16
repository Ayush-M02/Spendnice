"""Queries for users, sessions and sign-in attempts.

Finding who someone is has to start from an email or a token, so those lookups take no
`user_id`. Everything else is scoped to one.
"""

import uuid
from datetime import datetime, timedelta

from sqlalchemy import case, delete, or_, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from spendnice.core.limits import MAX_FAILED_SIGN_INS, SESSION_IDLE, SIGN_IN_LOCK
from spendnice.modules.auth.models import SignInAttempts, User, UserSession

# Failures further apart than this do not add up to a lock.
FAILURE_MEMORY = timedelta(days=1)


async def insert_user(
    session: AsyncSession, *, email: str, password_hash: str, now: datetime
) -> uuid.UUID | None:
    """Add a user, or return None if the email is taken, even by a request racing this one."""
    return await session.scalar(
        insert(User)
        .values(
            id=uuid.uuid4(),
            email=email,
            password_hash=password_hash,
            password_changed_at=now,
            terms_accepted_at=now,
        )
        .on_conflict_do_nothing(index_elements=["email"])
        .returning(User.id)
    )


async def find_user_by_email(session: AsyncSession, email: str) -> User | None:
    return await session.scalar(select(User).where(User.email == email))


async def lock_user(session: AsyncSession, user_id: uuid.UUID) -> User | None:
    """Load the latest row and hold it until the transaction ends."""
    return await session.scalar(
        select(User)
        .where(User.id == user_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )


async def find_session(session: AsyncSession, token_hash: str) -> tuple[UserSession, User] | None:
    row = (
        await session.execute(
            select(UserSession, User)
            .join(User, User.id == UserSession.user_id)
            .where(UserSession.token_hash == token_hash)
        )
    ).one_or_none()
    return None if row is None else (row[0], row[1])


async def touch_session(
    session: AsyncSession, user_id: uuid.UUID, session_id: uuid.UUID, *, now: datetime
) -> None:
    await session.execute(
        update(UserSession)
        .where(UserSession.user_id == user_id, UserSession.id == session_id)
        .values(last_seen_at=now)
    )


async def delete_session(session: AsyncSession, token_hash: str) -> uuid.UUID | None:
    """End the session holding this token and return whose it was."""
    return await session.scalar(
        delete(UserSession)
        .where(UserSession.token_hash == token_hash)
        .returning(UserSession.user_id)
    )


async def find_lock(session: AsyncSession, email_hash: str, *, now: datetime) -> datetime | None:
    """Return when the current lock ends, if there is one."""
    return await session.scalar(
        select(SignInAttempts.locked_until).where(
            SignInAttempts.email_hash == email_hash, SignInAttempts.locked_until > now
        )
    )


async def record_failure(session: AsyncSession, email_hash: str, *, now: datetime) -> bool:
    """Count a failed sign-in. Returns True if it caused a lock."""
    is_recent = SignInAttempts.last_failed_at > now - FAILURE_MEMORY
    failures = await session.scalar(
        insert(SignInAttempts)
        .values(email_hash=email_hash, failures=1, last_failed_at=now)
        .on_conflict_do_update(
            index_elements=["email_hash"],
            set_={
                "failures": case((is_recent, SignInAttempts.failures + 1), else_=1),
                "last_failed_at": now,
            },
        )
        .returning(SignInAttempts.failures)
    )
    if (failures or 0) < MAX_FAILED_SIGN_INS:
        return False
    # The upsert holds the row, so concurrent failures cannot lock twice.
    await session.execute(
        update(SignInAttempts)
        .where(SignInAttempts.email_hash == email_hash)
        .values(failures=0, locked_until=now + SIGN_IN_LOCK)
    )
    return True


async def clear_failures(session: AsyncSession, email_hash: str) -> None:
    await session.execute(delete(SignInAttempts).where(SignInAttempts.email_hash == email_hash))


async def delete_dead_sessions(session: AsyncSession, *, now: datetime) -> int:
    deleted = await session.scalars(
        delete(UserSession)
        .where(or_(UserSession.expires_at <= now, UserSession.last_seen_at <= now - SESSION_IDLE))
        .returning(UserSession.id)
    )
    return len(deleted.all())


async def delete_old_attempts(session: AsyncSession, *, now: datetime) -> int:
    # A lock is far shorter than FAILURE_MEMORY, so no live lock can be deleted.
    deleted = await session.scalars(
        delete(SignInAttempts)
        .where(SignInAttempts.last_failed_at <= now - FAILURE_MEMORY)
        .returning(SignInAttempts.email_hash)
    )
    return len(deleted.all())
