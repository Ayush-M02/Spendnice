from pathlib import Path

import pytest
from pydantic import ValidationError
from tests.support import PRODUCTION_MAIL, make_settings, random_key

from spendnice.core.config import MigrationSettings


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("app_encryption_keys", {"k1": "change-me"}),
        ("app_encryption_keys", {}),
        ("audit_hash_key", "change-me"),
        ("audit_hash_key", "change-me-but-padded-to-be-long-enough-to-pass"),
        ("database_url", "sqlite:///x.db"),
        ("app_origin", "not a url"),
        ("timezone_default", "Mars/Base"),
        ("env", "prod"),
        ("mail_from", "not an address"),
        ("smtp_username", "user-without-a-password"),
        ("google_client_id", "id-without-a-secret"),
        ("google_client_secret", "secret-without-an-id"),
        ("env", "production"),  # still on the local mail settings
    ],
)
def test_refuses_to_start_with_bad_settings(field: str, value: object) -> None:
    with pytest.raises(ValidationError) as caught:
        make_settings(**{field: value})
    # Startup errors reach the logs, so they must not quote the value.
    assert "input_value" not in str(caught.value)


def test_production_needs_encrypted_email_from_a_real_address() -> None:
    assert (
        make_settings(env="production", **PRODUCTION_MAIL).mail_from.email
        == "no-reply@spendnice.in"
    )
    for change in ({"smtp_security": "none"}, {"mail_from": "a@example.com"}):
        with pytest.raises(ValidationError):
            make_settings(env="production", **PRODUCTION_MAIL | change)


def test_origin_loses_its_trailing_slash() -> None:
    assert make_settings(app_origin="https://spendnice.in/").app_origin == "https://spendnice.in"


def test_secrets_are_masked() -> None:
    key = random_key()
    settings = make_settings(app_encryption_keys={"k1": key})
    assert key not in repr(settings)
    ring = settings.key_ring
    assert ring.decrypt(ring.encrypt("x", context="c"), context="c") == "x"


@pytest.mark.parametrize("query", ["", "?ssl=require"])
def test_production_needs_a_database_connection_with_verified_tls(query: str) -> None:
    url = f"postgresql+asyncpg://app:secret@db.internal/spendnice{query}"
    with pytest.raises(ValueError, match="verify-full"):
        make_settings(env="production", **PRODUCTION_MAIL | {"database_url": url})


def test_the_migration_job_must_say_which_environment_it_is(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.delenv("ENV", raising=False)
    monkeypatch.chdir(tmp_path)  # away from any .env file
    monkeypatch.setenv("DATABASE_MIGRATION_URL", "postgresql+asyncpg://o:o@localhost/spendnice")
    with pytest.raises(ValueError, match="env"):
        MigrationSettings()
