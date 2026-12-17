from pwdlib import PasswordHash
from pwdlib.hashers.argon2 import Argon2Hasher

from spendnice.core.security import check_password, hash_password, hash_token, new_token


async def test_accepts_only_the_right_password() -> None:
    stored = await hash_password("a short sentence")
    assert stored.startswith("$argon2id$")
    assert (await check_password("a short sentence", stored)).is_correct
    assert not (await check_password("A short sentence", stored)).is_correct


async def test_never_accepts_a_password_when_there_is_no_hash() -> None:
    assert not (await check_password("anything at all", None)).is_correct


async def test_offers_a_new_hash_when_the_old_one_is_weak() -> None:
    weak = PasswordHash((Argon2Hasher(time_cost=1, memory_cost=8192),)).hash("a short sentence")
    check = await check_password("a short sentence", weak)
    assert check.new_hash is not None
    assert (await check_password("a short sentence", check.new_hash)).new_hash is None


def test_tokens_are_random_and_stored_as_hashes() -> None:
    first, second = new_token(), new_token()
    assert first != second
    assert len(first) >= 43
    assert hash_token(first) == hash_token(first) != first
