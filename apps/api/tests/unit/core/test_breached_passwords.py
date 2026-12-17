import hashlib
from collections.abc import Callable

import httpx
import pytest
from tests.support import ReadLogs

from spendnice.core.breached_passwords import BreachedPasswords

DIGEST = hashlib.sha1(b"password123456").hexdigest().upper()
OTHER = f"{'0' * 35}:12"


async def ask(handler: Callable[[httpx.Request], httpx.Response]) -> bool:
    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        return await BreachedPasswords(client).contains("password123456")


async def test_sends_only_five_characters_of_the_hash() -> None:
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(200, text=f"{OTHER}\r\n{DIGEST[5:]}:9001\r\n")

    assert await ask(handler)
    assert str(requests[0].url) == f"https://api.pwnedpasswords.com/range/{DIGEST[:5]}"
    assert requests[0].content == b""
    assert DIGEST[5:] not in str(requests[0].headers)


@pytest.mark.parametrize("body", [OTHER, f"{DIGEST[5:]}:0", ""])
async def test_ignores_other_hashes_and_padding(body: str) -> None:
    assert not await ask(lambda _: httpx.Response(200, text=body))


def refuse_connection(request: httpx.Request) -> httpx.Response:
    raise httpx.ConnectTimeout("slow", request=request)


@pytest.mark.parametrize("handler", [refuse_connection, lambda _: httpx.Response(503)])
async def test_lets_people_through_with_a_warning_when_the_service_is_down(
    handler: Callable[[httpx.Request], httpx.Response], log_lines: ReadLogs
) -> None:
    assert not await ask(handler)
    (line,) = log_lines()
    assert (line["event"], line["level"]) == ("breach_check.unavailable", "warning")
    assert DIGEST[:5] not in str(line)
