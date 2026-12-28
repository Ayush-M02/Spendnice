# CLAUDE.md — Spendnice

Spendnice is a personal finance web app for people in India. Users add income and expenses by hand (uploading a bank statement comes after launch; until then it shows as Coming soon), see where their money went, set budgets, get friendly budget alerts, and check their emergency fund cover. Everything is in ₹ (INR).

The product has **two screens**: **Wallet View** and **Budget**, plus Settings and Profile at the bottom of the sidebar. Read `docs/PRODUCT_SPEC.md` before building any feature.

This is a monorepo with two apps. Each has its own `CLAUDE.md` with stack-specific rules, which Claude Code loads when you work inside that folder:

| App | Path | What it is |
|---|---|---|
| **API** | `apps/api/` | Python 3.13 · FastAPI · SQLAlchemy 2.0 · **Alembic** · PostgreSQL · Procrastinate worker. Owns all data, business rules, auth and file processing |
| **Web** | `apps/web/` | Next.js 16 · React · TypeScript · Tailwind v4 · Radix UI. Renders the UI and calls the API. No database access, no business maths |

The API's OpenAPI schema is the contract. The web app's API client and Zod schemas are **generated** from it with Orval, never written by hand.

## Commands (run from the repo root)

```bash
make setup                         # uv sync (api) + pnpm install (web, e2e) + missing .env files
docker compose up -d db minio      # only Postgres + MinIO, for native migrations
make dev                           # whole stack in Docker with live reload; open Caddy on :8080
make migrate                       # alembic upgrade head
make migration m="add budgets"     # alembic revision --autogenerate -m "..."
make seed                          # demo user (development only); categories come from a migration
make api-client                    # export OpenAPI from the API, regenerate web client with Orval
make lint                          # ruff + mypy + import-linter (api); eslint + tsc (web)
make test                          # pytest (api) + vitest (web)
make e2e                           # Playwright against the full stack
make check                         # lint + test (run before saying a task is done)
```

Open the app at http://localhost:8080 (Caddy sends `/api/*` to FastAPI and everything else to Next.js, so cookies stay same-origin).

## Golden rules (do not break these)

1. **Business logic lives only in the API.** Balances, budget states, alert copy, emergency fund maths, categorisation and dedupe are Python, in `apps/api/src/spendnice/modules/<module>/domain/`. The web app displays what the API returns and never recalculates it.
2. **Money is integer paise.** Store and calculate amounts as integers (`amount_paise`). Never use `float` for money. The API sends paise as integers; the web formats them only with `formatINR()` (₹1,50,000).
3. **Dates are calendar dates in the user's time zone** (default `Asia/Kolkata`). Display `DD MMM YYYY` (`11 Dec 2026`). Earliest allowed transaction date: **01 Sep 2026**. Never read the clock inside domain code; pass `today` in.
4. **Every query is scoped to the signed-in user.** Repositories take `user_id` from the `CurrentUser` dependency, never from the request body or URL.
5. **Validate every input at the boundary** with Pydantic (API) and the generated Zod schemas (web forms). One schema per shape; the API is the source of truth.
6. **One home per piece of logic.** Search before you write a helper. Shared infrastructure lives in `apps/api/src/spendnice/core/` and `apps/web/src/lib/`. Duplicated logic is a bug.
7. **Errors go through `AppError`** and the global exception handlers. Do not add try/except unless `docs/ERROR_HANDLING_AND_LOGGING.md` §3 says to. Never swallow an error or return a stack trace.
8. **Log with structlog (`get_logger`) in the API**, never `print`. Never log passwords, PDF passwords, tokens, cookies, emails, phone numbers, transaction descriptions or amounts. The web app does not log user data to the browser console.
9. **Transfers are not expenses.** Own-account moves, card bill payments, ATM withdrawals and savings/SIP transfers have type `transfer` and are excluded from Total expenses and budgets.
10. **Schema changes only through Alembic migrations.** Change the SQLAlchemy models, autogenerate, read and fix the migration, commit both. Never edit a migration that has been applied.
11. **Modules talk through their public API** (`__init__.py` in Python, `index.ts` in web). import-linter and ESLint enforce this.
12. **Secrets live only in env vars**, validated at startup. Never hard-code, log or expose them (no `NEXT_PUBLIC_` secrets). Do not read `.env` files.
13. **Use Sage design tokens, not raw values.** Income green with +, expense red with −, warning amber with an icon. Category colours and icons come from the category registry.

## Where things live

| Need | Go to |
|---|---|
| What a feature must do | `docs/PRODUCT_SPEC.md` |
| How the system fits together | `docs/ARCHITECTURE.md` |
| Where to put a file | `docs/FOLDER_STRUCTURE.md` |
| Tables, money, calculation formulas | `docs/DATA_MODEL.md` |
| Auth, uploads, headers, OWASP checklist | `docs/SECURITY.md` |
| Exceptions, try/except rules, logging | `docs/ERROR_HANDLING_AND_LOGGING.md` |
| Code style, DRY, tests, git | `docs/CONVENTIONS.md` |
| Colours, type, components, copy tone | `docs/DESIGN_SYSTEM.md` |
| What each screen looks like | Final design, linked from `docs/DESIGN_SYSTEM.md` |
| Logo spec and files | `docs/design/LOGO.md`, `apps/web/public/brand/` |
| Build order | `docs/ROADMAP.md` |

Read the doc that matches your task first. If code and docs disagree, stop and ask; if a decision changes, update the doc in the same change.

## How to work in this repo

1. **Plan first** for anything bigger than a small fix: list the files you will touch in each app.
2. **API first.** Build the endpoint with tests, run `make api-client`, then build the UI on the generated client.
3. **Write tests with the change.** Domain functions: unit tests. Endpoints: integration tests against real Postgres, including a cross-user test. User flows: Playwright.
4. **Run `make check`** before saying a task is done. Do not skip, disable or weaken tests or lint rules to get green.

## Definition of done

- `make check` passes; the generated API client is up to date.
- Inputs validated; queries scoped by `user_id`; no secrets or PII in logs.
- Loading, empty and error states exist for every new UI.
- Works in light and dark mode, at 360px wide and on desktop, and with keyboard only.
- Money as ₹ with Indian grouping; dates as `DD MMM YYYY`.
- Docs updated if behaviour, schema or a rule changed.

## Never

- Never use `float` for money, or calculate money in the web app.
- Never trust `user_id`, ownership, file type or file size sent by the client.
- Never build SQL with f-strings or string concatenation; never use `dangerouslySetInnerHTML`.
- Never keep uploaded statements after extraction, or store the PDF password.
- Never write `except: pass`, bare `except Exception` without re-raising or translating, or `catch {}`.
- Never hand-edit generated files (`apps/web/src/api/generated/`, applied Alembic migrations).
- Never add a dependency without saying why.
- Never commit `.env*` files (except `.env.example`).
