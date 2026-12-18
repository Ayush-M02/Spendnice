"""Readiness and public configuration."""

from sqlalchemy.exc import SQLAlchemyError

from spendnice.core import limits
from spendnice.core.db import Database
from spendnice.core.errors import ServiceUnavailableError
from spendnice.modules.system.schemas import PublicConfig


async def check_ready(database: Database) -> None:
    """Raise unless the database answers."""
    try:
        await database.ping()
    except (SQLAlchemyError, OSError) as exc:
        raise ServiceUnavailableError("database did not answer") from exc


def public_config(*, google_sign_in: bool) -> PublicConfig:
    """Return the limits that are safe to publish."""
    return PublicConfig(
        max_statement_bytes=limits.MAX_STATEMENT_BYTES,
        max_attachment_bytes=limits.MAX_ATTACHMENT_BYTES,
        max_profile_photo_bytes=limits.MAX_PROFILE_PHOTO_BYTES,
        max_transaction_paise=limits.MAX_TRANSACTION_PAISE,
        earliest_transaction_date=limits.EARLIEST_TRANSACTION_DATE,
        google_sign_in=google_sign_in,
    )
