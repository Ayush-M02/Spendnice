import os

import pytest

from spendnice.core.crypto import DecryptionError, KeyRing, keyed_hash


def test_round_trip() -> None:
    ring = KeyRing({"k1": os.urandom(32)})
    token = ring.encrypt("pässword", context="import-1")
    assert "pässword" not in token
    assert ring.decrypt(token, context="import-1") == "pässword"
    assert ring.encrypt("pässword", context="import-1") != token


def test_old_key_still_decrypts_after_rotation() -> None:
    old, new = os.urandom(32), os.urandom(32)
    token = KeyRing({"k1": old}).encrypt("secret", context="c")
    rotated = KeyRing({"k2": new, "k1": old})
    assert rotated.decrypt(token, context="c") == "secret"
    assert rotated.encrypt("secret", context="c").startswith("k2.")


def test_refuses_another_context_tampering_and_unknown_keys() -> None:
    ring = KeyRing({"k1": os.urandom(32)})
    token = ring.encrypt("secret", context="import-1")
    for bad in ("k9." + token[3:], token[:-4] + "AAAA", "k1.AAAA", "k1.!!", ""):
        with pytest.raises(DecryptionError):
            ring.decrypt(bad, context="import-1")
    with pytest.raises(DecryptionError):
        ring.decrypt(token, context="import-2")


@pytest.mark.parametrize("keys", [{}, {"k1": b"short"}, {"a.b": bytes(32)}, {"": bytes(32)}])
def test_rejects_unusable_keys(keys: dict[str, bytes]) -> None:
    with pytest.raises(ValueError, match="key"):
        KeyRing(keys)


def test_keyed_hash_depends_on_key_and_value() -> None:
    assert keyed_hash(b"a", "1.2.3.4") == keyed_hash(b"a", "1.2.3.4")
    assert keyed_hash(b"a", "1.2.3.4") != keyed_hash(b"b", "1.2.3.4")
    assert "1.2.3.4" not in keyed_hash(b"a", "1.2.3.4")
