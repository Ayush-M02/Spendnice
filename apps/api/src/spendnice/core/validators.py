"""Input types shared by request models. Messages come from `core.errors`."""

import unicodedata
from typing import Annotated

from email_validator import EmailNotValidError, validate_email
from pydantic import AfterValidator, BeforeValidator, SecretStr, WithJsonSchema

from spendnice.core.errors import FieldMessage
from spendnice.core.limits import (
    MAX_EMAIL_CHARS,
    MAX_FULL_NAME_CHARS,
    MAX_PASSWORD_CHARS,
    MIN_PASSWORD_CHARS,
)


def _email(value: str) -> str:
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
    WithJsonSchema({"type": "string", "format": "email", "maxLength": MAX_EMAIL_CHARS}),
]
type FullName = Annotated[
    str,
    AfterValidator(_full_name),
    WithJsonSchema({"type": "string", "minLength": 1, "maxLength": MAX_FULL_NAME_CHARS}),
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
