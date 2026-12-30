"""Input types shared by request models. Messages come from `core.errors`."""

import re
import unicodedata
from datetime import date
from typing import Annotated, Any

from email_validator import EmailNotValidError, validate_email
from pydantic import AfterValidator, BeforeValidator, Field, SecretStr, WithJsonSchema

from spendnice.core.errors import FieldMessage
from spendnice.core.limits import (
    EARLIEST_TRANSACTION_DATE,
    MAX_CITY_CHARS,
    MAX_EMAIL_CHARS,
    MAX_FULL_NAME_CHARS,
    MAX_OTHER_NAME_CHARS,
    MAX_PASSWORD_CHARS,
    MAX_SAVINGS_PAISE,
    MAX_TRANSACTION_PAISE,
    MIN_PASSWORD_CHARS,
)
from spendnice.core.money import Paise, parse_inr

# Ten digits starting 6 to 9, with spaces or hyphens anywhere, after an optional +91, 91 or 0.
_PHONE_PATTERN = r"^(\+?91|0)?[ -]*[6-9]([ -]*[0-9]){9}$"
_PHONE_DIGITS = 10

# A hint for forms, looser than `_email` on purpose. `"format": "email"` would make the
# generated web check refuse addresses that we accept, such as a&b@example.com.
_EMAIL_PATTERN = r"^[^\s@]+@[^\s@]+\.[^\s@]+$"


def _without_default(schema: dict[str, Any]) -> None:
    schema.pop("default", None)


def unset() -> Any:  # `Any`: stands in for a value of the field's own type
    """Mark a field of a PATCH body as optional but not nullable.

    Read the body with `model_dump(exclude_unset=True)`, which leaves out what was not sent.
    """
    return Field(default=None, json_schema_extra=_without_default)


def _email(value: str) -> str:
    # Before the parser, which would read a megabyte to say no.
    if len(value.strip()) > MAX_EMAIL_CHARS:
        raise ValueError(FieldMessage.EMAIL_INVALID)
    try:
        # No DNS lookup: it is slow, and the verification email is the real test.
        parsed = validate_email(value.strip(), check_deliverability=False)
    except EmailNotValidError as exc:
        raise ValueError(FieldMessage.EMAIL_INVALID) from exc
    if len(parsed.normalized) > MAX_EMAIL_CHARS:
        raise ValueError(FieldMessage.EMAIL_INVALID)
    return parsed.normalized.lower()


def without_control_characters(value: str) -> str:
    """Reject characters that could corrupt logs, emails or exports. Any script is fine."""
    if any(unicodedata.category(char) == "Cc" for char in value):
        raise ValueError(FieldMessage.CONTROL_CHARACTERS)
    return value


def _full_name(value: str) -> str:
    value = without_control_characters(value.strip())
    if not value:
        raise ValueError(FieldMessage.NAME_MISSING)
    if len(value) > MAX_FULL_NAME_CHARS:
        raise ValueError(FieldMessage.NAME_TOO_LONG)
    return value


def _phone(value: str) -> str | None:
    value = value.strip()
    if not value:
        return None
    if re.fullmatch(_PHONE_PATTERN, value) is None:
        raise ValueError(FieldMessage.PHONE_INVALID)
    return re.sub(r"[^0-9]", "", value)[-_PHONE_DIGITS:]


def _city(value: str) -> str | None:
    value = without_control_characters(value.strip())
    if len(value) > MAX_CITY_CHARS:
        raise ValueError(FieldMessage.CITY_TOO_LONG)
    return value or None


def _other_name(value: str) -> str | None:
    value = without_control_characters(value.strip())
    if len(value) > MAX_OTHER_NAME_CHARS:
        raise ValueError(FieldMessage.OTHER_NAME_TOO_LONG)
    return value or None


def _amount(value: object) -> Paise:
    return _rupees(value, minimum=1, maximum=MAX_TRANSACTION_PAISE)


def _savings(value: object) -> Paise:
    return _rupees(value, minimum=0, maximum=MAX_SAVINGS_PAISE)


def _rupees(value: object, *, minimum: Paise, maximum: Paise) -> Paise:
    # Only text: a bare number would leave it unclear whether it means rupees or paise.
    if not isinstance(value, str):
        raise ValueError(FieldMessage.AMOUNT_INVALID)
    value = value.strip()
    if not value:
        raise ValueError(FieldMessage.AMOUNT_MISSING)
    try:
        paise = parse_inr(value)
    except ValueError as exc:
        raise ValueError(FieldMessage.AMOUNT_INVALID) from exc
    if paise < minimum:
        raise ValueError(FieldMessage.AMOUNT_NOT_POSITIVE)
    if paise > maximum:
        raise ValueError(FieldMessage.AMOUNT_TOO_LARGE)
    return paise


def _date_given(value: object) -> object:
    if value is None or (isinstance(value, str) and not value.strip()):
        raise ValueError(FieldMessage.DATE_MISSING)
    return value


def _transaction_date(value: date) -> date:
    # Not in the future is checked by the service, which knows the user's today.
    if value < EARLIEST_TRANSACTION_DATE:
        raise ValueError(FieldMessage.DATE_TOO_EARLY)
    return value


def _keep_spaces(value: object) -> object:
    # Our input models trim strings, which would silently change a password. Wrapping it
    # first hides it from that step.
    return SecretStr(value) if isinstance(value, str) else value


def _existing_password(value: SecretStr) -> SecretStr:
    if not 1 <= len(value) <= MAX_PASSWORD_CHARS:
        raise ValueError(FieldMessage.PASSWORD_MISSING)
    return value


def _new_password(value: SecretStr) -> SecretStr:
    if len(value) < MIN_PASSWORD_CHARS:
        raise ValueError(FieldMessage.PASSWORD_TOO_SHORT)
    if len(value) > MAX_PASSWORD_CHARS:
        raise ValueError(FieldMessage.PASSWORD_TOO_LONG)
    return value


# The JSON schemas give the generated web forms the same rules.
type Email = Annotated[
    str,
    AfterValidator(_email),
    WithJsonSchema({"type": "string", "pattern": _EMAIL_PATTERN, "maxLength": MAX_EMAIL_CHARS}),
]
type FullName = Annotated[
    str,
    AfterValidator(_full_name),
    WithJsonSchema({"type": "string", "minLength": 1, "maxLength": MAX_FULL_NAME_CHARS}),
]
# An empty phone or city becomes null, because that is what a cleared form field sends.
type Phone = Annotated[
    str,
    AfterValidator(_phone),
    WithJsonSchema({"type": "string", "pattern": f"{_PHONE_PATTERN}|^$"}),
]
# What an Others or Other income transaction was for. Empty means none.
type OtherName = Annotated[
    str,
    AfterValidator(_other_name),
    WithJsonSchema({"type": "string", "maxLength": MAX_OTHER_NAME_CHARS}),
]
type City = Annotated[
    str,
    AfterValidator(_city),
    WithJsonSchema({"type": "string", "maxLength": MAX_CITY_CHARS}),
]
# For signing in: says nothing about the rules for new passwords, which may have changed.
type ExistingPassword = Annotated[
    SecretStr,
    BeforeValidator(_keep_spaces),
    AfterValidator(_existing_password),
    WithJsonSchema(
        {"type": "string", "format": "password", "minLength": 1, "maxLength": MAX_PASSWORD_CHARS}
    ),
]
type NewPassword = Annotated[
    SecretStr,
    BeforeValidator(_keep_spaces),
    AfterValidator(_new_password),
    WithJsonSchema(
        {
            "type": "string",
            "format": "password",
            "minLength": MIN_PASSWORD_CHARS,
            "maxLength": MAX_PASSWORD_CHARS,
        }
    ),
]
# A rupee amount typed into a form ("1,50,000.50"), parsed into paise. Forms send a string, so
# the web never turns rupees into paise itself.
type RupeeAmount = Annotated[
    Paise,
    BeforeValidator(_amount),
    WithJsonSchema({"type": "string", "minLength": 1, "maxLength": 20, "examples": ["450.50"]}),
]
# The same, for amounts that may be zero, such as savings.
type SavingsAmount = Annotated[
    Paise,
    BeforeValidator(_savings),
    WithJsonSchema({"type": "string", "minLength": 1, "maxLength": 20, "examples": ["25,000"]}),
]
type TransactionDate = Annotated[
    date,
    BeforeValidator(_date_given),
    AfterValidator(_transaction_date),
    WithJsonSchema({"type": "string", "format": "date"}),
]


_MONTH_PATTERN = r"^[0-9]{4}-(0[1-9]|1[0-2])$"


def _month(value: object) -> object:
    if not isinstance(value, str) or re.fullmatch(_MONTH_PATTERN, value) is None:
        raise ValueError(FieldMessage.DATE_MISSING)
    return f"{value}-01"


# "2026-12", as the first day of that month.
type Month = Annotated[
    date,
    BeforeValidator(_month),
    WithJsonSchema({"type": "string", "pattern": _MONTH_PATTERN, "examples": ["2026-12"]}),
]
