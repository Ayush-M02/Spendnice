"""Request and response shapes for creating an account and reading who is signed in."""

import uuid
from typing import Literal

from pydantic import BaseModel, ConfigDict

from spendnice.core.validators import Email, FullName, NewPassword
from spendnice.modules.preferences import Theme


class SignUpRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    full_name: FullName
    email: Email
    password: NewPassword


class SignUpResult(BaseModel):
    """The same whether or not the email already had an account."""

    next_step: Literal["check_email"] = "check_email"


class Me(BaseModel):
    """The signed-in user, for the app shell."""

    id: uuid.UUID
    full_name: str
    email: str
    is_email_verified: bool
    theme: Theme
