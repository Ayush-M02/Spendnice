"""Response shapes for the public system routes."""

from datetime import date
from typing import Literal

from pydantic import BaseModel


class HealthStatus(BaseModel):
    status: Literal["ok"]


class PublicConfig(BaseModel):
    """Limits the web shows as hints. The API enforces them."""

    max_statement_bytes: int
    max_attachment_bytes: int
    max_profile_photo_bytes: int
    max_transaction_paise: int
    earliest_transaction_date: date
    # Whether to show "Continue with Google".
    google_sign_in: bool
