"""Create the demo user, Ananya Iyer, for local development: `make seed`.

She gets sample transactions from 01 Sep 2026 to today, so every screen has something to show.
Her password is public, so this refuses to run anywhere but a local stack.
"""

import asyncio
import datetime as dt
import sys

from spendnice.core.audit import ClientInfo
from spendnice.core.config import Environment, Settings, get_settings
from spendnice.core.db import Database, SessionFactory
from spendnice.core.limits import EARLIEST_TRANSACTION_DATE
from spendnice.core.security import hash_password
from spendnice.modules.account import create_account
from spendnice.modules.auth import find_user_id, mark_email_verified
from spendnice.modules.categories import TransactionType
from spendnice.modules.profile import HouseholdType, ProfileUpdate, today_for_user, update_profile
from spendnice.modules.transactions import (
    NewTransaction,
    PaymentMethod,
    Source,
    has_transactions,
    record_transactions,
)

EMAIL = "ananya.iyer@example.com"
PASSWORD = "seven quiet mangoes"  # noqa: S105 - local demo account only

_I, _E, _T = TransactionType.INCOME, TransactionType.EXPENSE, TransactionType.TRANSFER
_UPI, _DEBIT, _CREDIT, _NET, _CASH = (
    PaymentMethod.UPI,
    PaymentMethod.DEBIT_CARD,
    PaymentMethod.CREDIT_CARD,
    PaymentMethod.NET_BANKING,
    PaymentMethod.CASH,
)

# Her month (PRODUCT_SPEC.md §1): day, type, category, rupees, payment method.
_MONTH = (
    (1, _I, "salary", 60_000, _NET),
    (2, _T, "xsave", 5_000, _NET),
    (3, _E, "rent", 12_000, _NET),
    (4, _E, "groc", 2_150, _UPI),
    (5, _T, "xcard", 6_400, _NET),
    (6, _E, "food", 640, _UPI),
    (7, _T, "xsave", 10_000, _NET),
    (8, _E, "trans", 320, _UPI),
    (9, _E, "util", 1_180, _NET),
    (11, _E, "shop", 1_899, _CREDIT),
    (12, _E, "food", 380, _CREDIT),
    (13, _E, "trans", 500, _UPI),
    (14, _E, "util", 599, _UPI),
    (15, _E, "ent", 649, _CREDIT),
    (16, _E, "groc", 860, _UPI),
    (18, _E, "food", 520, _UPI),
    (19, _E, "health", 430, _UPI),
    (20, _E, "groc", 1_640, _DEBIT),
    (22, _E, "trans", 140, _UPI),
    (23, _E, "ent", 700, _UPI),
    (24, _E, "edu", 1_500, _CREDIT),
    (25, _E, "food", 890, _CREDIT),
    (26, _E, "oth", 450, _CASH),
    (27, _E, "trans", 260, _UPI),
    (28, _E, "food", 60, _CASH),
)
_ONCE = (
    (dt.date(2026, 9, 30), _I, "interest", 412, _NET),
    (dt.date(2026, 10, 18), _I, "freelance", 6_000, _UPI),
    (dt.date(2026, 10, 21), _I, "refund", 1_299, _CREDIT),
)

type _Row = tuple[dt.date, TransactionType, str, int, PaymentMethod]


def demo_transactions(today: dt.date) -> list[NewTransaction]:
    """Return her transactions from 01 Sep 2026 to `today`."""
    rows: list[_Row] = list(_ONCE)
    month = EARLIEST_TRANSACTION_DATE
    while month <= today:
        rows += [
            (month.replace(day=day), kind, category, rupees, method)
            for day, kind, category, rupees, method in _MONTH
        ]
        month = (month + dt.timedelta(days=31)).replace(day=1)
    rows.sort(key=lambda row: row[0])
    return [
        NewTransaction(
            date=day,
            type=kind,
            category_id=category,
            amount_paise=rupees * 100,
            payment_method=None if kind is TransactionType.INCOME else method,
        )
        for day, kind, category, rupees, method in rows
        if day <= today
    ]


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


async def seed_transactions(session_factory: SessionFactory) -> int:
    """Give the demo user sample transactions, unless she has some. Returns how many."""
    async with session_factory() as session, session.begin():
        user_id = await find_user_id(session, EMAIL)
        if user_id is None or await has_transactions(session, user_id):
            return 0
        entries = demo_transactions(await today_for_user(session, user_id))
        await record_transactions(session, user_id, entries, source=Source.MANUAL)
        return len(entries)


async def main() -> None:
    """Seed the configured database and say how to sign in."""
    settings = get_settings()
    refuse_unless_local(settings)
    database = Database(str(settings.database_url))
    try:
        created = await seed(database.session_factory)
        added = await seed_transactions(database.session_factory)
    finally:
        await database.close()
    sys.stdout.write(
        f"Demo user {'created' if created else 'already exists, left alone'}"
        f"{f', with {added} sample transactions' if added else ''}.\n"
        f"  Email:    {EMAIL}\n  Password: {PASSWORD}\n"
    )


if __name__ == "__main__":
    asyncio.run(main())
