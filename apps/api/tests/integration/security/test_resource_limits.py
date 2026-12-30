"""Limits that keep one person from using up the server (SECURITY.md §7)."""

import asyncio
import uuid
from collections.abc import AsyncIterator

import pytest
from httpx import AsyncClient
from tests.support import SignInAs

from spendnice.core import uploads
from spendnice.core.db import Database
from spendnice.core.errors import ValidationError
from spendnice.core.rate_limit import Limit, client_network
from spendnice.modules.auth import deps
from spendnice.modules.transactions import repository, service


async def test_reads_are_limited_per_user(
    client: AsyncClient, sign_in_as: SignInAs, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(deps, "READS_PER_USER", Limit("reads.user", 2, 60))
    await sign_in_as("Ananya Iyer")
    paths = ["/api/v1/budgets", "/api/v1/alerts", "/api/v1/auth/me"]
    assert [(await client.get(path)).status_code for path in paths] == [200, 200, 429]
    client.cookies.clear()
    await sign_in_as("Rohan Mehta")
    assert (await client.get(paths[0])).status_code == 200


async def test_an_export_that_is_too_large_is_refused(
    client: AsyncClient, sign_in_as: SignInAs, monkeypatch: pytest.MonkeyPatch
) -> None:
    await sign_in_as("Ananya Iyer")
    monkeypatch.setattr(service, "MAX_EXPORT_ROWS", -1)
    response = await client.get("/api/v1/exports/transactions.csv")
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "EXPORT_TOO_LARGE"


async def test_another_site_cannot_start_an_export(
    client: AsyncClient, sign_in_as: SignInAs
) -> None:
    await sign_in_as("Ananya Iyer")
    headers = {"Sec-Fetch-Site": "cross-site"}
    response = await client.get("/api/v1/exports/transactions.csv", headers=headers)
    assert response.status_code == 403


async def test_a_slow_upload_is_dropped(monkeypatch: pytest.MonkeyPatch) -> None:
    async def slow() -> AsyncIterator[bytes]:
        await asyncio.sleep(1)
        yield b"late"

    monkeypatch.setattr(uploads, "UPLOAD_SECONDS", 0.01)
    with pytest.raises(ValidationError):
        async with uploads.received_file(slow(), max_bytes=10):
            pass


@pytest.mark.parametrize(
    ("address", "network"),
    [
        ("203.0.113.7", "203.0.113.7"),
        ("::ffff:203.0.113.7", "203.0.113.7"),
        ("2001:db8:1:2:3:4:5:6", "2001:db8:1:2::/64"),
    ],
)
def test_one_ipv6_network_counts_as_one_caller(address: str, network: str) -> None:
    assert client_network(address) == network


async def test_receipt_saves_for_one_user_wait_for_each_other(database: Database) -> None:
    # Real connections: the lock is what stops two uploads both fitting under the quota.
    user_id = uuid.uuid4()
    async with (
        database.session_factory() as first,
        database.session_factory() as second,
        first.begin(),
    ):
        await repository.lock_receipts(first, user_id)
        async with second.begin():
            await repository.lock_receipts(second, uuid.uuid4())
        with pytest.raises(TimeoutError):
            async with asyncio.timeout(0.5), second.begin():
                await repository.lock_receipts(second, user_id)
