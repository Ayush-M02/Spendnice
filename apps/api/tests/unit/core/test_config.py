import pytest
from pydantic import ValidationError
from tests.support import make_settings, random_key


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
    ],
)
def test_refuses_to_start_with_bad_settings(field: str, value: object) -> None:
    with pytest.raises(ValidationError) as caught:
        make_settings(**{field: value})
    # Startup errors reach the logs, so they must not quote the value.
    assert "input_value" not in str(caught.value)


def test_origin_loses_its_trailing_slash() -> None:
    assert make_settings(app_origin="https://spendnice.in/").app_origin == "https://spendnice.in"


def test_secrets_are_masked() -> None:
    key = random_key()
    settings = make_settings(app_encryption_keys={"k1": key})
    assert key not in repr(settings)
    ring = settings.key_ring
    assert ring.decrypt(ring.encrypt("x", context="c"), context="c") == "x"
