"""Request and response shapes for signing in."""

import uuid
from dataclasses import dataclass
from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, SecretStr

from spendnice.core.validators import Email, ExistingPassword, NewPassword

# Secret so that it stays out of logs and error messages.
type LinkToken = Annotated[SecretStr, Field(min_length=1, max_length=100)]
type NextStep = Literal["check_email", "sign_in"]


class SignInRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    email: Email
    password: ExistingPassword
    keep_signed_in: bool = True


class EmailRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    email: Email


class LinkRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    token: LinkToken


class ResetPasswordRequest(LinkRequest):
    password: NewPassword


class ChangePasswordRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    current_password: ExistingPassword
    new_password: NewPassword


class ChangeEmailRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    new_email: Email
    current_password: ExistingPassword


class CheckEmail(BaseModel):
    """The same whether or not the email has an account."""

    next_step: Literal["check_email"] = "check_email"


class LinkRenewal(BaseModel):
    """`sign_in` means the email is already verified, so no link was sent."""

    next_step: NextStep


@dataclass(frozen=True, slots=True)
class SignedInUser:
    """Who is making the request. Other modules get this from `CurrentUser`."""

    id: uuid.UUID
    email: str
    is_email_verified: bool
    # Null for people who only use Google.
    password_changed_at: datetime | None
    # A new email waiting to be confirmed.
    pending_email: str | None


class SessionRecord(BaseModel):
    """A signed-in device, for Export my data."""

    model_config = ConfigDict(from_attributes=True)

    created_at: datetime
    last_seen_at: datetime
    expires_at: datetime
    user_agent: str


class AccountRecord(BaseModel):
    """What the account holds about the person, for Export my data. No hashes or tokens."""

    email: str
    pending_email: str | None
    email_verified_at: datetime | None
    signs_in_with_google: bool
    has_password: bool
    password_changed_at: datetime | None
    terms_accepted_at: datetime
    created_at: datetime
    sessions: list[SessionRecord]
