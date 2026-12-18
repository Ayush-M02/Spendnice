"""Request and response shapes for creating an account and reading who is signed in."""

import uuid
from datetime import date

from pydantic import BaseModel, ConfigDict

from spendnice.core.validators import Email, FullName, NewPassword
from spendnice.modules.preferences import Theme


class SignUpRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    full_name: FullName
    email: Email
    password: NewPassword


class Me(BaseModel):
    """The signed-in user, for the app shell."""

    id: uuid.UUID
    full_name: str
    email: str
    is_email_verified: bool
    # A new email waiting for the person to use the link sent to it.
    pending_email: str | None
    # Null for people who only use Google.
    password_changed_on: date | None
    theme: Theme
    photo_url: str | None
