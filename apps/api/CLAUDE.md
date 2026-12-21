# CLAUDE.md — Spendnice API (apps/api)

Python backend. Root rules in `/CLAUDE.md` apply; these add the Python specifics.

## Stack
Python 3.13 · uv · FastAPI · Pydantic v2 + pydantic-settings · SQLAlchemy 2.0 (async, asyncpg) · Alembic · Procrastinate (Postgres job queue) · pwdlib[argon2] · structlog · pytest + Testcontainers · ruff · mypy (strict) · import-linter

## Commands (from apps/api)
```bash
uv sync
# The API and worker run in Docker: use `make dev` from the repo root. Started natively on
# Windows they fail, because psycopg (the job queue's driver) needs a Linux-style event loop.
docker compose logs -f api worker
uv run alembic upgrade head
uv run alembic revision --autogenerate -m "add category budgets"
uv run pytest                                    # all tests (starts its own Postgres and MinIO)
uv run pytest tests/unit/budgets -k repeat       # a subset
uv run ruff check . && uv run ruff format --check . && uv run mypy src && uv run lint-imports
uv run python -m spendnice.scripts.export_openapi ../../openapi.json
```

## Module shape (`src/spendnice/modules/<name>/`)
| File | Role |
|---|---|
| `__init__.py` | Public API: re-export the service functions and schemas other modules may use |
| `router.py` | FastAPI routes. Thin: dependencies, call one service function, return a schema |
| `schemas.py` | Pydantic request and response models (the OpenAPI contract) |
| `service.py` | Use cases. Takes `session`, `user_id`, validated input |
| `repository.py` | All SQLAlchemy queries for this module's tables. `user_id` is always the first argument after `session` |
| `models.py` | SQLAlchemy ORM models (imported by `db/models.py` so Alembic sees them) |
| `domain/` | Pure functions and dataclasses. No I/O, no clock, no SQLAlchemy |
| `tasks.py` | Procrastinate tasks (only modules that need background work) |

## Python rules
- Type hints everywhere; `mypy --strict` passes. No `Any` unless at a library edge with a comment.
- Money: `int` paise. Parse user input with `core.money.parse_inr()` (uses `Decimal`, rejects >2 decimals). Never `float`.
- Dates: `datetime.date` for transaction dates; aware `datetime` in UTC for timestamps. "Today" comes from `core.dates.today_for(user)`.
- Async all the way: `async def` routes, `AsyncSession`, no blocking I/O in the event loop. CPU-heavy parsing runs in the worker.
- One DB session per request via the `DbSession` dependency; one transaction per use case (`async with session.begin()` in the service).
- Use `select()` 2.0 style. No raw SQL strings; if you need SQL, use `text()` with bound parameters and a comment explaining why.
- Every write a person could see on another device calls `core.live_sync.notify_user_changed(session, user_id)` inside its transaction, and is listed in `tests/integration/live/test_live.py`.
- Response models always declared (`response_model` or return annotation) so no internal field leaks.
- Pydantic models: `model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)` for inputs.
- Raise `AppError` subclasses from `core.errors`; the global handlers turn them into JSON. Do not return error dicts by hand.
- Logging: `log = get_logger(__name__)`; `log.info("transaction.created", transaction_id=...)`. Event names are dotted, past tense.
- Tests: `tests/unit/<module>/` for domain (use Hypothesis for money and date maths), `tests/integration/<module>/` for endpoints with the async `client` fixture. Every repository function has a cross-user test.
