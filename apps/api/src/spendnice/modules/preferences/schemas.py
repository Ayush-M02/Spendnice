"""Request and response shapes for preferences."""

from typing import Literal

from pydantic import BaseModel, ConfigDict

from spendnice.core.validators import unset
from spendnice.modules.preferences.models import Theme

type WarnThreshold = Literal[70, 80, 90]


class PreferencesUpdate(BaseModel):
    """Only the fields that are sent change."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    theme: Theme = unset()
    alerts_enabled: bool = unset()
    humour_enabled: bool = unset()
    warn_threshold_pct: WarnThreshold = unset()
    large_expense_alert: bool = unset()
    email_monthly: bool = unset()
    email_weekly: bool = unset()
    email_product: bool = unset()


class PreferencesDetails(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    theme: Theme
    alerts_enabled: bool
    humour_enabled: bool
    warn_threshold_pct: int
    large_expense_alert: bool
    # For the label beside the switch. The amount cannot be changed yet.
    large_expense_paise: int
    email_monthly: bool
    email_weekly: bool
    email_product: bool
