"""Queries for users, sessions and sign-in attempts.

Finding who someone is has to start from an email or a token, so those lookups take no
`user_id`. Everything else is scoped to one.
"""

import uuid
from collections.abc import Collection
from datetime import datetime, timedelta

from sqlalchemy import case, delete, or_, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from spendnice.core.limits import MAX_FAILED_SIGN_INS, SESSION_IDLE, SIGN_IN_LOCK
from spendnice.modules.auth.models import AuthToken, SignInAttempts, TokenPurpose, User, UserSession

# Failures further apart than this do not add up to a lock.
FAILURE_MEMORY = timedelta(days=1)
# An expired verification link can still ask for a new one for this long.
EXPIRED_LINK_MEMORY = timedelta(days=7)


async def insert_user(
    session: AsyncSession,
    *,
    email: str,
    password_hash: str | None,
    now: datetime,
    google_sub: str | None = None,
) -> uuid.UUID | None:
    """Add a user, or return None if the email is taken, even by a request racing this one.

    With `google_sub` the email counts as verified: Google said so.
    """
    return await session.scalar(
        insert(User)
        .values(
            id=uuid.uuid4(),
            email=email,
            password_hash=password_hash,
            google_sub=google_sub,
            email_verified_at=now if google_sub else None,
            password_changed_at=now,
            terms_accepted_at=now,
        )
        .on_conflict_do_nothing(index_elements=["email"])
        .returning(User.id)
    )


async def find_user(session: AsyncSession, user_id: uuid.UUID) -> User | None:
    return await session.scalar(select(User).where(User.id == user_id))


async def find_user_by_google_sub(session: AsyncSession, google_sub: str) -> User | None:
    return await session.scalar(select(User).where(User.google_sub == google_sub))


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


async def delete_user(session: AsyncSession, user_id: uuid.UUID) -> None:
    """Delete the user. Every table holding their data cascades from `users`."""
    await session.execute(delete(User).where(User.id == user_id))


async def list_sessions(session: AsyncSession, user_id: uuid.UUID) -> list[UserSession]:
    rows = await session.scalars(
        select(UserSession).where(UserSession.user_id == user_id).order_by(UserSession.created_at)
    )
    return list(rows)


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


async def delete_sessions(
    session: AsyncSession, user_id: uuid.UUID, *, keep: uuid.UUID | None = None
) -> None:
    """End every session of a user, except `keep`."""
    await session.execute(
        delete(UserSession).where(
            UserSession.user_id == user_id, UserSession.id.is_distinct_from(keep)
        )
    )


async def rotate_session(
    session: AsyncSession,
    user_id: uuid.UUID,
    session_id: uuid.UUID,
    *,
    token_hash: str,
    now: datetime,
) -> bool:
    """Give a session a new token without extending it. Returns False if it has ended."""
    rotated = await session.scalar(
        update(UserSession)
        .where(UserSession.user_id == user_id, UserSession.id == session_id)
        .values(token_hash=token_hash, created_at=now, last_seen_at=now)
        .returning(UserSession.id)
    )
    return rotated is not None


def add_token(
    session: AsyncSession,
    user_id: uuid.UUID,
    *,
    purpose: TokenPurpose,
    token_hash: str,
    expires_at: datetime,
) -> None:
    session.add(
        AuthToken(user_id=user_id, purpose=purpose, token_hash=token_hash, expires_at=expires_at)
    )


async def find_token(
    session: AsyncSession, token_hash: str, *, purpose: TokenPurpose
) -> AuthToken | None:
    """Return a link's token, even if it is used or expired."""
    return await session.scalar(
        select(AuthToken).where(AuthToken.token_hash == token_hash, AuthToken.purpose == purpose)
    )


async def use_token(
    session: AsyncSession,
    user_id: uuid.UUID,
    token_hash: str,
    *,
    purpose: TokenPurpose,
    now: datetime,
) -> bool:
    """Use up a token. Returns False if it was already used or has expired."""
    used = await session.scalar(
        update(AuthToken)
        .where(
            AuthToken.user_id == user_id,
            AuthToken.token_hash == token_hash,
            AuthToken.purpose == purpose,
            AuthToken.used_at.is_(None),
            AuthToken.expires_at > now,
        )
        .values(used_at=now)
        .returning(AuthToken.id)
    )
    return used is not None


async def void_tokens(
    session: AsyncSession, user_id: uuid.UUID, purposes: Collection[TokenPurpose], *, now: datetime
) -> None:
    """Stop a user's unused links from working."""
    await session.execute(
        update(AuthToken)
        .where(
            AuthToken.user_id == user_id,
            AuthToken.purpose.in_(purposes),
            AuthToken.used_at.is_(None),
        )
        .values(used_at=now)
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


async def delete_old_tokens(session: AsyncSession, *, now: datetime) -> int:
    deleted = await session.scalars(
        delete(AuthToken)
        .where(AuthToken.expires_at <= now - EXPIRED_LINK_MEMORY)
        .returning(AuthToken.id)
    )
    return len(deleted.all())
