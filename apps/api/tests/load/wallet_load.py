"""Load test for the screens' reads, with five years of data (ROADMAP.md M6, ARCHITECTURE.md §10).

Run it with `make load-test`, which uses a throwaway database. Never point it at real data:
it refuses anything but a local environment.

Five years cannot be entered today, because nothing is allowed before 01 Sep 2026. So every
process here moves the clock to 31 Aug 2031 with time-machine, a dev dependency, and the data
runs from Sep 2026 to Aug 2031, as it will for someone who joined at launch.

    python -m tests.load.wallet_load seed      # users, transactions, sessions: spendnice_load only
    python -m tests.load.wallet_load serve     # the API on 127.0.0.1:8100, one process
    python -m tests.load.wallet_load drive     # the requests, then the results
"""

import asyncio
import json
import random
import statistics
import sys
import time
import uuid
from collections import defaultdict
from collections.abc import Callable
from contextlib import contextmanager
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

import httpx
import time_machine
from sqlalchemy import func, select, update

from spendnice.core.audit import ClientInfo
from spendnice.core.config import Environment, get_settings
from spendnice.core.db import Database
from spendnice.core.security import hash_password
from spendnice.modules.account import create_account
from spendnice.modules.auth import mark_email_verified, start_session
from spendnice.modules.transactions import NewTransaction, Source, record_transactions
from spendnice.modules.transactions.models import Transaction
from spendnice.scripts.seed_demo import demo_transactions

# 31 Aug 2031, midday in India: five years after launch.
NOW = datetime(2031, 8, 31, 6, 30, tzinfo=UTC)
TODAY = NOW.date()
# A heavy user adds about 150 transactions a month, 9,000 in five years; an ordinary one 25.
HEAVY_USERS, HEAVY_COPIES = 10, 6
ORDINARY_USERS = 190
DELETED_SHARE = 0.03
PASSWORD = "load test password"  # a throwaway database only
SESSIONS = Path("/tmp/load-sessions.json")  # inside a throwaway container
BASE_URL = "http://127.0.0.1:8100"
ORIGIN = {"Origin": "http://localhost:8080"}

# Written down before the first run: every page read under 300 ms at the 95th percentile,
# with 50 people each making about one request a second, on one API process.
TARGET_P95_MS = 300
USERS_AT_ONCE = 50
SECONDS = 60


@contextmanager
def in_2031() -> Any:
    with time_machine.travel(NOW, tick=True):
        yield


def say(text: str) -> None:
    """Write a line of the report. The script's output is its result."""
    sys.stdout.write(text + "\n")


def percentile(values: list[float], share: float) -> float:
    """The value `share` of the way up `values`, which are sorted."""
    return values[min(len(values) - 1, int(share * len(values)))]


# run.sh makes this database and drops it afterwards.
LOAD_DATABASE = "spendnice_load"


def refuse_unless_local() -> None:
    """Exit unless this is the throwaway database on a development machine.

    Seeding adds 376,000 rows and marks 3% of every transaction deleted, so it must never
    meet the local database with the demo account, let alone a real one.
    """
    settings = get_settings()
    if settings.env is not Environment.LOCAL:
        sys.exit(f"The load test is for a local throwaway database only, not {settings.env}.")
    database = urlsplit(str(settings.database_url)).path.lstrip("/")
    if database != LOAD_DATABASE:
        sys.exit(f"The load test runs only on {LOAD_DATABASE}, not {database}: use make load-test.")


def _copies(copies: int, rng: random.Random) -> list[NewTransaction]:
    month = demo_transactions(TODAY)
    return [
        replace(entry, amount_paise=max(100, entry.amount_paise + rng.randint(-99, 99) * 100))
        for _ in range(copies)
        for entry in month
    ]


async def seed() -> list[dict[str, object]]:
    """Add the users and their data, and return a session for each."""
    refuse_unless_local()
    rng = random.Random(2031)
    database = Database(str(get_settings().database_url))
    password_hash = await hash_password(PASSWORD)
    client = ClientInfo(ip_hash="load", user_agent="load test")
    sessions: list[dict[str, object]] = []
    started = time.perf_counter()
    try:
        for index in range(HEAVY_USERS + ORDINARY_USERS):
            heavy = index < HEAVY_USERS
            async with database.session_factory() as session, session.begin():
                outcome = await create_account(
                    session,
                    full_name=f"Load {index}",
                    email=f"load-{index}-{uuid.uuid4()}@example.com",
                    password_hash=password_hash,
                    client=client,
                )
                user_id = outcome.user_id
                assert user_id is not None
                await mark_email_verified(session, user_id)
                entries = _copies(HEAVY_COPIES if heavy else 1, rng)
                await record_transactions(session, user_id, entries, source=Source.MANUAL)
                token, _ = await start_session(
                    session, user_id, keep_signed_in=True, client=client, replaced_token=None
                )
            sessions.append({"token": token, "heavy": heavy})
        async with database.session_factory() as session, session.begin():
            # Some deleted rows, as Undo leaves them until the purge.
            await session.execute(
                update(Transaction).where(func.random() < DELETED_SHARE).values(deleted_at=NOW)
            )
            total = await session.scalar(select(func.count()).select_from(Transaction))
        async with database.session_factory() as session:
            connection = await session.connection()
            await connection.exec_driver_sql("ANALYZE")
            await session.commit()
    finally:
        await database.close()
    took = time.perf_counter() - started
    say(f"seeded {len(sessions)} users, {total} transactions in {took:.0f}s")
    return sessions


def serve() -> None:
    refuse_unless_local()
    import uvicorn  # only this command needs it

    with in_2031():
        uvicorn.run("spendnice.main:app", host="127.0.0.1", port=8100, access_log=False)


@dataclass(frozen=True, slots=True)
class Read:
    name: str
    url: Callable[[random.Random], str]


READS = (
    Read("wallet summary, this month", lambda _: "/api/v1/wallet/summary"),
    Read(
        "wallet summary, five years",
        lambda _: "/api/v1/wallet/summary?mode=custom&from=2026-09-01&to=2031-08-31",
    ),
    Read(
        "wallet category",
        lambda r: f"/api/v1/wallet/categories/{r.choice(['food', 'groc', 'trans'])}",
    ),
    Read("transactions, first page", lambda _: "/api/v1/transactions"),
    Read("transactions, deep page", lambda r: f"/api/v1/transactions?page={r.randint(20, 60)}"),
    Read("transactions, filtered", lambda _: "/api/v1/transactions?category_id=food&type=expense"),
    Read("transactions stats", lambda _: "/api/v1/transactions/stats"),
    Read("budgets", lambda _: "/api/v1/budgets"),
    Read("budgets vs actual", lambda _: "/api/v1/budgets/vs-actual"),
    Read("alerts", lambda _: "/api/v1/alerts"),
    Read("emergency fund", lambda _: "/api/v1/emergency-fund"),
)


def _client(token: str) -> httpx.AsyncClient:
    return httpx.AsyncClient(
        base_url=BASE_URL,
        cookies={"__Host-sn_session": token},
        headers=ORIGIN,
        timeout=30,
    )


async def _set_budgets(sessions: list[dict[str, Any]]) -> None:
    for entry in sessions:
        async with _client(entry["token"]) as client:
            for method, url, body in (
                (
                    "PUT",
                    "/api/v1/budgets/overall",
                    {"amount": "40,000", "period": "monthly", "start_date": "2026-09-01"},
                ),
                ("PUT", "/api/v1/budgets/categories/food", {"amount": "6,000"}),
                ("PUT", "/api/v1/budgets/categories/groc", {"amount": "5,000"}),
                (
                    "PUT",
                    "/api/v1/emergency-fund",
                    {
                        "essentials": "30,000",
                        "target_months": 6,
                        "current_savings": "1,50,000",
                        "monthly_contribution": "10,000",
                    },
                ),
            ):
                response = await client.request(method, url, json=body)
                assert response.status_code == 200, (url, response.status_code, response.text)


async def _person(
    entry: dict[str, Any],
    rng: random.Random,
    until: float,
    timings: dict[str, list[float]],
    think: bool,
) -> None:
    async with _client(entry["token"]) as client:
        while time.perf_counter() < until:
            read = rng.choice(READS)
            started = time.perf_counter()
            response = await client.get(read.url(rng))
            took = (time.perf_counter() - started) * 1000
            # A refused or failed request would look fast, so it stops the run.
            if response.status_code != 200:
                raise SystemExit(f"{read.name}: {response.status_code} {response.text[:200]}")
            timings[f"{read.name}{' (heavy user)' if entry['heavy'] else ''}"].append(took)
            if think:
                await asyncio.sleep(rng.uniform(0.5, 1.5))


async def _exports(sessions: list[dict[str, Any]], timings: dict[str, list[float]]) -> None:
    # One of each per person: they share a limit of 10 an hour.
    async def one(entry: dict[str, Any]) -> None:
        async with _client(entry["token"]) as client:
            for name, method, url, body in (
                ("export CSV, everything", "GET", "/api/v1/exports/transactions.csv", None),
                (
                    "export my data",
                    "POST",
                    "/api/v1/exports/my-data",
                    {"current_password": PASSWORD},
                ),
            ):
                started = time.perf_counter()
                response = await client.request(method, url, json=body)
                if response.status_code != 200:
                    raise SystemExit(f"{name}: {response.status_code} {response.text[:200]}")
                kind = " (heavy user)" if entry["heavy"] else ""
                timings[f"{name}{kind}"].append((time.perf_counter() - started) * 1000)

    # Ten at once, as if ten people pressed it in the same second.
    for start in range(0, len(sessions), 10):
        await asyncio.gather(*(one(entry) for entry in sessions[start : start + 10]))


async def _while_pinging(work: Any) -> list[float]:
    """Run `work`, timing a tiny request every 50 ms until it ends."""
    stalls: list[float] = []
    task = asyncio.ensure_future(work)
    async with httpx.AsyncClient(base_url=BASE_URL, timeout=30) as client:
        while not task.done():
            started = time.perf_counter()
            await client.get("/api/v1/health")
            stalls.append((time.perf_counter() - started) * 1000)
            await asyncio.sleep(0.05)
    await task
    return stalls


def _report(
    title: str, timings: dict[str, list[float]], seconds: float, target: int | None
) -> bool:
    count = sum(len(values) for values in timings.values())
    say(f"\n{title}: {count} requests in {seconds:.0f}s, {count / seconds:.1f} a second")
    say(f"{'read':45} {'n':>6} {'p50':>7} {'p95':>7} {'p99':>7} {'max':>7}")
    within = True
    for name in sorted(timings):
        values = sorted(timings[name])
        p95, p99 = percentile(values, 0.95), percentile(values, 0.99)
        mark = ""
        if target is not None and p95 > target:
            within, mark = False, "  over target"
        say(
            f"{name:45} {len(values):>6} {statistics.median(values):>7.0f} {p95:>7.0f}"
            f" {p99:>7.0f} {values[-1]:>7.0f}{mark}"
        )
    return within


async def drive(sessions: list[dict[str, Any]]) -> None:
    await _set_budgets(sessions)
    rng = random.Random(7)
    # Half the people are heavy users, so their worst case is well sampled.
    heavy = [entry for entry in sessions if entry["heavy"]]
    ordinary = [entry for entry in sessions if not entry["heavy"]]
    people = [
        heavy[i % len(heavy)] if i % 2 else ordinary[i % len(ordinary)]
        for i in range(USERS_AT_ONCE)
    ]

    results = []
    for title, think in (
        ("Target load, about one request a second each", True),
        ("No pauses, to find the ceiling", False),
    ):
        timings: dict[str, list[float]] = defaultdict(list)
        started = time.perf_counter()
        until = started + SECONDS
        await asyncio.gather(
            *(
                _person(person, random.Random(rng.random()), until, timings, think)
                for person in people
            )
        )
        results.append(
            _report(title, timings, time.perf_counter() - started, TARGET_P95_MS if think else None)
        )

    timings = defaultdict(list)
    started = time.perf_counter()
    stalls = await _while_pinging(_exports(sessions, timings))
    _report("Exports, ten at once", timings, time.perf_counter() - started, None)
    # What everyone else waits while exports run: the API has one event loop.
    _report(
        "Health checks during the exports", {"health": stalls}, time.perf_counter() - started, None
    )
    verdict = "met" if results[0] else "MISSED"
    say(f"\nTarget, p95 under {TARGET_P95_MS} ms at {USERS_AT_ONCE} people: {verdict}")


def main() -> None:
    command = sys.argv[1] if len(sys.argv) > 1 else ""
    if command == "seed":
        with in_2031():
            SESSIONS.write_text(json.dumps(asyncio.run(seed())))
    elif command == "serve":
        serve()
    elif command == "drive":
        asyncio.run(drive(json.loads(SESSIONS.read_text())))
    else:
        sys.exit("usage: python -m tests.load.wallet_load seed|serve|drive")


if __name__ == "__main__":
    main()
