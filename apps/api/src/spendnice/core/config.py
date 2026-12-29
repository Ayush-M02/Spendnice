"""Environment settings, validated once at startup. Values are never logged or echoed in errors."""

from base64 import b64decode
from enum import StrEnum
from functools import lru_cache
from typing import Annotated, Literal, Self
from zoneinfo import available_timezones

from pydantic import (
    AfterValidator,
    Field,
    HttpUrl,
    NameEmail,
    PostgresDsn,
    SecretStr,
    UrlConstraints,
    field_validator,
    model_validator,
)
from pydantic_settings import BaseSettings, SettingsConfigDict

from spendnice.core.crypto import KEY_BYTES, KeyRing

_PLACEHOLDER = "change-me"
_MIN_HASH_KEY_CHARS = 32


class Environment(StrEnum):
    LOCAL = "local"
    TEST = "test"
    STAGING = "staging"
    PRODUCTION = "production"


class SmtpSecurity(StrEnum):
    """How the connection to the mail server is encrypted."""

    NONE = "none"
    STARTTLS = "starttls"  # usually port 587
    TLS = "tls"  # usually port 465


def _without_trailing_slash(url: str) -> str:
    HttpUrl(url)
    return url.rstrip("/")


type AsyncpgDsn = Annotated[PostgresDsn, UrlConstraints(allowed_schemes=["postgresql+asyncpg"])]


def _has_verified_tls(url: PostgresDsn) -> bool:
    return ("ssl", "verify-full") in url.query_params()


type BaseUrl = Annotated[str, AfterValidator(_without_trailing_slash)]


class _EnvSettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_ignore_empty=True,
        extra="ignore",
        frozen=True,
        # Without this a startup failure would print secret values to the logs.
        hide_input_in_errors=True,
    )


class MigrationSettings(_EnvSettings):
    """Read only by Alembic, so the running app never needs the schema owner's password."""

    # Set ENV in the migration job too, or the check below cannot know it is production.
    env: Environment = Environment.LOCAL
    database_migration_url: AsyncpgDsn

    @model_validator(mode="after")
    def _verified_migration_tls(self) -> Self:
        if self.env is Environment.PRODUCTION and not _has_verified_tls(
            self.database_migration_url
        ):
            raise ValueError("DATABASE_MIGRATION_URL must end in ?ssl=verify-full")
        return self


class Settings(_EnvSettings):
    """Everything the API and worker need."""

    env: Environment
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    app_origin: BaseUrl
    app_version: str = "dev"
    timezone_default: str = "Asia/Kolkata"

    database_url: AsyncpgDsn

    app_encryption_keys: dict[str, SecretStr] = Field(min_length=1)
    audit_hash_key: SecretStr

    s3_endpoint_url: BaseUrl | None = None
    # Signed URLs contain the host, and a browser cannot resolve a Docker hostname.
    s3_public_endpoint_url: BaseUrl | None = None
    s3_region: str
    s3_bucket: str
    s3_access_key_id: SecretStr
    s3_secret_access_key: SecretStr

    # The defaults reach a local Mailpit. Production must replace them (checked below).
    mail_from: NameEmail = NameEmail("Spendnice", "no-reply@example.com")
    smtp_host: str = "localhost"
    smtp_port: int = Field(default=1025, ge=1, le=65535)
    smtp_security: SmtpSecurity = SmtpSecurity.NONE
    smtp_username: str | None = None
    smtp_password: SecretStr | None = None

    # Google sign-in stays hidden until both are set.
    google_client_id: str | None = None
    google_client_secret: SecretStr | None = None

    @field_validator("timezone_default")
    @classmethod
    def _known_timezone(cls, value: str) -> str:
        if value not in available_timezones():
            raise ValueError("must be an IANA time zone name")
        return value

    @field_validator("app_encryption_keys")
    @classmethod
    def _valid_keys(cls, keys: dict[str, SecretStr]) -> dict[str, SecretStr]:
        KeyRing(_decode_keys(keys))
        return keys

    @field_validator("audit_hash_key")
    @classmethod
    def _strong_hash_key(cls, key: SecretStr) -> SecretStr:
        value = key.get_secret_value()
        if value.startswith(_PLACEHOLDER) or len(value) < _MIN_HASH_KEY_CHARS:
            raise ValueError(f"must be a random value of at least {_MIN_HASH_KEY_CHARS} characters")
        return key

    @model_validator(mode="after")
    def _safe_email_settings(self) -> Self:
        if (self.smtp_username is None) != (self.smtp_password is None):
            raise ValueError("set both SMTP_USERNAME and SMTP_PASSWORD, or neither")
        if self.smtp_security is SmtpSecurity.NONE and (self.is_production or self.smtp_password):
            # Emails carry sign-in links, so they need encrypting as much as the password does.
            raise ValueError("SMTP_SECURITY must be starttls or tls")
        if self.is_production and self.mail_from.email.endswith("@example.com"):
            raise ValueError("MAIL_FROM must be a real address")
        if self.is_production and not _has_verified_tls(self.database_url):
            raise ValueError("DATABASE_URL must end in ?ssl=verify-full")
        return self

    @model_validator(mode="after")
    def _google_pair(self) -> Self:
        if (self.google_client_id is None) != (self.google_client_secret is None):
            raise ValueError("set both GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET, or neither")
        return self

    @property
    def is_production(self) -> bool:
        return self.env is Environment.PRODUCTION

    @property
    def logs_json(self) -> bool:
        return self.env is not Environment.LOCAL

    @property
    def key_ring(self) -> KeyRing:
        return KeyRing(_decode_keys(self.app_encryption_keys))

    @property
    def hash_key(self) -> bytes:
        return self.audit_hash_key.get_secret_value().encode()

    @classmethod
    def from_env(cls) -> Self:
        """Load from the environment and `.env`."""
        return cls()


def _decode_keys(keys: dict[str, SecretStr]) -> dict[str, bytes]:
    decoded: dict[str, bytes] = {}
    for key_id, secret in keys.items():
        try:
            key = b64decode(secret.get_secret_value(), validate=True)
        except ValueError:
            key = b""
        if len(key) != KEY_BYTES:
            raise ValueError(f"each key must be {KEY_BYTES} random bytes, base64 encoded")
        decoded[key_id] = key
    return decoded


@lru_cache
def get_settings() -> Settings:
    """Return the process-wide settings. Entry points call this; everything else is handed them."""
    return Settings.from_env()
