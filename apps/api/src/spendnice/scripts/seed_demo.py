"""Create the demo user, Ananya Iyer, for local development: `make seed`.

Her password is public, so this refuses to run anywhere but a local stack.
"""

import asyncio
import sys

from spendnice.core.audit import ClientInfo
from spendnice.core.config import Environment, Settings, get_settings
from spendnice.core.db import Database, SessionFactory
from spendnice.core.security import hash_password
from spendnice.modules.account import create_account
from spendnice.modules.auth import mark_email_verified
from spendnice.modules.profile import HouseholdType, ProfileUpdate, update_profile

EMAIL = "ananya.iyer@example.com"
PASSWORD = "seven quiet mangoes"  # noqa: S105 - local demo account only


def refuse_unless_local(settings: Settings) -> None:
    """Exit unless this is a development machine."""
    if settings.env is not Environment.LOCAL:
        sys.exit(f"The demo user is for local development only, not {settings.env}.")


async def seed(session_factory: SessionFactory) -> bool:
    """Create the demo user. Returns False, changing nothing, if she already exists."""
    password_hash = await hash_password(PASSWORD)
    async with session_factory() as session:
        async with session.begin():
            outcome = await create_account(
                session,
                full_name="Ananya Iyer",
                email=EMAIL,
                password_hash=password_hash,
                client=ClientInfo(ip_hash="seed", user_agent="make seed"),
            )
            if not outcome.is_new or outcome.user_id is None:
                return False
            await mark_email_verified(session, outcome.user_id)
        await update_profile(
            session,
            outcome.user_id,
            ProfileUpdate(
                phone="9876543210",
                city="Bengaluru",
                household_type=HouseholdType.YOUNG_PROFESSIONAL,
            ),
        )
    return True


async def main() -> None:
    """Seed the configured database and say how to sign in."""
    settings = get_settings()
    refuse_unless_local(settings)
    database = Database(str(settings.database_url))
    try:
        created = await seed(database.session_factory)
    finally:
        await database.close()
    sys.stdout.write(
        f"Demo user {'created' if created else 'already exists, left alone'}.\n"
        f"  Email:    {EMAIL}\n  Password: {PASSWORD}\n"
    )


if __name__ == "__main__":
    asyncio.run(main())
