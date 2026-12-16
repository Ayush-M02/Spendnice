"""Request and response shapes for signing in."""

import uuid
from dataclasses import dataclass

from pydantic import BaseModel, ConfigDict

from spendnice.core.validators import Email, ExistingPassword


class SignInRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    email: Email
    password: ExistingPassword
    keep_signed_in: bool = True


@dataclass(frozen=True, slots=True)
class SignedInUser:
    """Who is making the request. Other modules get this from `CurrentUser`."""

    id: uuid.UUID
    email: str
    is_email_verified: bool
