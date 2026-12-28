"""Request and response shapes for downloads of the user's data."""

import datetime as dt

from pydantic import BaseModel, ConfigDict

from spendnice.core.audit import SecurityEvent
from spendnice.core.validators import ExistingPassword
from spendnice.modules.auth import AccountRecord
from spendnice.modules.budgets import BudgetHistory
from spendnice.modules.emergency_fund import FundInputs
from spendnice.modules.preferences import PreferencesDetails
from spendnice.modules.profile import ProfileRecord
from spendnice.modules.transactions import TransactionDetails


class MyDataRequest(BaseModel):
    """Exporting everything asks for the password again (SECURITY.md §2)."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    current_password: ExistingPassword


class MyData(BaseModel):
    """Everything Spendnice holds about the person (SECURITY.md §10), as `spendnice-data.json`.

    Amounts are whole paise (₹1 = 100). Receipts and the photo are listed, not included.
    Left out on purpose: password and token hashes, the Google account id, file locations,
    transactions deleted and waiting for their purge, and descriptions kept from before
    24 Dec 2026, which are never shown (PRODUCT_SPEC.md §4.5).
    """

    exported_at: dt.datetime
    account: AccountRecord
    profile: ProfileRecord
    preferences: PreferencesDetails
    transactions: list[TransactionDetails]
    budgets: BudgetHistory
    emergency_fund: FundInputs | None
    security_events: list[SecurityEvent]
