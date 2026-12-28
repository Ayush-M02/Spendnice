"""Request and response shapes for the profile."""

from datetime import date

from pydantic import BaseModel, ConfigDict

from spendnice.core.validators import City, FullName, Phone, unset
from spendnice.modules.profile.models import HouseholdType


class ProfileUpdate(BaseModel):
    """Only the fields that are sent change. Null clears an optional one."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    full_name: FullName = unset()
    phone: Phone | None = unset()
    city: City | None = unset()
    household_type: HouseholdType | None = unset()


class ProfileDetails(BaseModel):
    full_name: str
    phone: str | None
    city: str | None
    household_type: HouseholdType | None
    timezone: str
    # Changes whenever the photo does, so browsers never show an old one.
    photo_url: str | None
    member_since: date


class ProfileRecord(BaseModel):
    """The profile, for Export my data. The photo itself stays out: only whether there is one."""

    full_name: str
    phone: str | None
    city: str | None
    household_type: HouseholdType | None
    timezone: str
    has_photo: bool
    member_since: date
