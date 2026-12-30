# Architecture

How Spendnice is built and why. The stack is a **recommendation** (Python backend chosen by Ayush on 13 Dec 2026). If you change a part of it, update this file first, then the `CLAUDE.md` files and any doc that names the old choice.

## 1. Goals that shape the design

- **Correct money maths**: one implementation of every formula, consistent on every screen.
- **Private by default**: statements and transactions are sensitive personal data (India's DPDP Act 2023).
- **Simple to run**: one database, three processes (web, api, worker), no microservices.
- **Modular**: each feature is a module with a public API, so it can grow without rewrites.
- **Fast on phones**: most users will open it on a mid-range Android phone.

## 2. Stack

### Backend (`apps/api`)
| Concern | Choice | Why |
|---|---|---|
| Language and tooling | Python 3.13, **uv** (deps, lockfile, venv) | Fast, reproducible installs |
| Web framework | **FastAPI** | Async, typed, generates the OpenAPI contract the frontend is built from |
| Validation | **Pydantic v2**; **pydantic-settings** for env; **email-validator** for email addresses | One model per request/response shape |
| ORM | **SQLAlchemy 2.0** (async) with **asyncpg** | Mature, typed `select()` API |
| Migrations | **Alembic** (autogenerate from SQLAlchemy models, reviewed by hand) | Versioned, reversible schema changes |
| Database | **PostgreSQL 16+** | Constraints, `bigint` money, also hosts the job queue |
| Background jobs | **Procrastinate** (Postgres-based task queue, async) | Durable jobs without adding Redis. It has no asyncpg connector, so it brings **psycopg** for its own connections; our queries stay on asyncpg |
| Auth | In-house **session auth**: **pwdlib[argon2]** password hashing, opaque session tokens stored hashed in Postgres, HttpOnly cookies; optional Google sign-in with OpenID Connect, its ID tokens checked by **joserfc** | Small, auditable, no third-party user store. Not JWT: a stored session can be revoked at once on sign-out or password change |
| Live sync | **WebSocket** (`/api/v1/live`, from M2b) with Postgres **`LISTEN`/`NOTIFY`** between processes | Other devices update without polling, and no Redis is needed (§6.5) |
| Files | **aioboto3** to an S3-compatible private bucket (AWS S3 `ap-south-1` or Cloudflare R2; MinIO locally) | MinIO withdrew its own images, so we pin Chainguard's build of it by digest |
| Statement parsing | CSV: stdlib `csv` + `charset-normalizer`; XLSX: **openpyxl** (read-only, values only) with **defusedxml**; XLS: **xlrd**; PDF: **pdfplumber** (pdfminer.six, supports passwords); type sniffing: **filetype** + own checks | Covers PDF, CSV, XLS, XLSX safely |
| Images | **Pillow** | Re-encode profile photos, strip EXIF |
| Outgoing HTTP | **httpx** | Async; used for the breached-password check |
| Encryption | **cryptography** (AES-256-GCM) | Short-lived secrets (PDF passwords in job payloads) |
| Logging | **structlog** (JSON) with contextvars | Structured, request-scoped |
| Errors | **sentry-sdk** (optional) | |
| Email | SMTP through one `core/mailer.py` (**aiosmtplib**), sent by the worker. Mailpit locally, Resend or AWS SES in production | One code path for every provider |
| Tests | **pytest**, pytest-asyncio, httpx `AsyncClient`, **testcontainers** (Postgres, MinIO), **Hypothesis**, polyfactory | |
| Quality | **ruff** (lint + format), **mypy --strict**, **import-linter**, pip-audit | |
| Server | **uvicorn** behind Caddy (`fastapi dev` locally, for reload) | |

### Frontend (`apps/web`)
| Concern | Choice |
|---|---|
| Framework | **Next.js 16** (App Router, Server Components), React, TypeScript strict, pnpm |
| API client | **Orval** generates a typed client, TanStack Query hooks and **Zod** schemas from the API's OpenAPI file |
| Data | Server components fetch on the server; **TanStack Query** for client mutations and import polling |
| UI | **Tailwind CSS v4** mapped to Sage tokens, **Radix UI** primitives, line icons (lucide style), DM Sans via `next/font` |
| Forms | **React Hook Form** + generated Zod schemas |
| Charts | Small in-house SVG components with **d3-shape** / **d3-scale** (donut with category icons inside slices) |
| Tests | **Vitest**, Testing Library, **Playwright** (end to end across web + api) |
| Quality | ESLint (boundaries, no-console), Prettier, `tsc --noEmit` |

### Mobile (after launch)
A React Native app built with **Expo** in its own `apps/mobile/`, calling the same API. The web app stays on Next.js. Business rules are already shared because they live in the API; the generated client and Zod schemas can be shared too. Screens are written separately for each app. Move the generated client to a shared package when the mobile app starts, not before.

### Platform
| Concern | Choice |
|---|---|
| Entry point | **Caddy** reverse proxy: `/api/*` → FastAPI, everything else → Next.js. One origin, so cookies are first-party and no CORS is needed |
| Containers | Docker images for `web` and `api` (the worker uses the api image). Docker Compose locally |
| Hosting | Any container host in or near India (Render, Railway, Fly.io, AWS ECS); managed Postgres with backups and point-in-time recovery |
| CI | GitHub Actions: ruff, mypy, import-linter, pytest, pip-audit; eslint, tsc, vitest, pnpm audit; Playwright smoke; check generated client is up to date |

## 3. System overview

```mermaid
flowchart LR
  B[Browser] -->|HTTPS| C[Caddy]
  C -->|/*| W[Next.js web]
  C -->|/api/*| A[FastAPI api]
  W -->|server-side fetch with session cookie| A
  A --> SVC[Module services]
  SVC --> DOM[Pure domain functions]
  SVC --> REPO[Repositories: SQLAlchemy]
  REPO --> DB[(PostgreSQL)]
  SVC -->|defer job| DB
  WK[Procrastinate worker] --> DB
  WK --> S3[(Private object storage)]
  A --> S3
```

- **Browser → API** (client mutations, uploads, polling) goes through Caddy at `/api/v1/...`.
- **Next.js server → API** (server component data loading) calls `API_INTERNAL_URL` directly and forwards the session cookie and `x-request-id`.
- **Browser ↔ API live sync** (from M2b) is a WebSocket through Caddy at `/api/v1/live` (§6.5).
- The **worker** shares the API codebase and database; it never serves HTTP. It exits if it loses the database, so every host must restart it automatically.
- The API trusts `X-Forwarded-For` only from Caddy's address (`FORWARDED_ALLOW_IPS`). Set it in every environment, or IP rate limits treat all visitors as one.

## 4. Backend layers

| Layer | Lives in | Does | Must not |
|---|---|---|---|
| **Router** | `modules/*/router.py` | Declare path, dependencies (`CurrentUser`, `DbSession`, rate limit), call one service function, return a response schema | Contain business rules or queries |
| **Service** | `modules/*/service.py` | Orchestrate a use case in one DB transaction; call domain functions; defer jobs after commit; record audit events | Know about HTTP (no `Request`, no status codes) |
| **Domain** | `modules/*/domain/*.py` | Pure functions: balances, budget alert state and copy, emergency fund, dedupe, categorisation rules | Do I/O, read the clock, import SQLAlchemy or FastAPI |
| **Repository** | `modules/*/repository.py` | All queries for the module's tables; `user_id` required | Be imported outside its module |
| **Core** | `core/*` | Config, DB engine, errors, logging, security, money, dates, storage, crypto, rate limit, mailer | Import from `modules` |

import-linter contracts enforce: `core` must not import `modules`; `domain` must not import `sqlalchemy`, `fastapi` or `core.db`; modules import each other only through the package `__init__`.

**Why this gives "no duplicate code"**: each formula has one domain function, each table one repository, each input one Pydantic schema (and the frontend's types and Zod schemas are generated from it), and every error path goes through one set of exception handlers.

## 5. Modules

| Module | Owns | Main endpoints |
|---|---|---|
| `auth` | Users, sessions, password hashing, reset and change-email tokens, `CurrentUser` dependency | `POST /auth/sign-in`, `/auth/sign-out`, `/auth/forgot-password`, `/auth/reset-password`, `/auth/change-password`, `/auth/change-email`, `/auth/confirm-email`, `/auth/google/start` |
| `profile` | Name, phone, city, household type, photo | `GET/PATCH /profile`, `GET/PUT/DELETE /profile/photo` |
| `preferences` | Theme, alerts, humour, threshold, email prefs | `GET/PATCH /preferences` |
| `categories` | The category **registry** (code), and the `categories` table that its migration fills | `GET /categories` |
| `accounts` (after M2) | Bank accounts, cards, cash (labels only; no opening balances) | `GET/POST/PATCH /accounts` |
| `transactions` | CRUD, filters, soft delete, restore, counts for the profile, receipts | `GET/POST /transactions`, `PATCH/DELETE /transactions/{id}`, `POST /transactions/{id}/restore`, `GET /transactions/stats`, `POST/DELETE /transactions/{id}/attachment`, `GET /attachments/{id}` (signed redirect) |
| `wallet` | Wallet View read model: period, KPIs, donut, category detail | `GET /wallet/summary?mode=&m=&from=&to=`, `GET /wallet/categories/{id}` |
| `budgets` | Overall + category budgets, budget vs actual | `GET /budgets?month=`, `PUT /budgets/overall`, `PUT /budgets/category-period`, `PUT/DELETE /budgets/categories/{id}`, `GET /budgets/vs-actual?month=` |
| `alerts` | Alert engine, humorous and serious copy, breach detection | `GET /alerts?month=`; `breaches` and `large_expense` inside transaction create and update responses, through `transactions.WriteWatch` |
| `emergency_fund` | Calculator inputs and result, essentials suggestion | `GET/PUT /emergency-fund`, `GET /emergency-fund/suggested-essentials` |
| `imports` | Upload, extraction task, parsers, bank adapters, categoriser, dedupe, review, commit | `POST /imports`, `GET /imports/{id}`, `PATCH /imports/{id}/rows`, `POST /imports/{id}/commit`, `POST /imports/{id}/cancel`, `POST /imports/{id}/password` |
| `exports` | CSV export of the list's filters (Excel, PDF later); Export my data, a ZIP of `spendnice-data.json` and `transactions.csv` after the password, sharing the CSV's limit of 10 an hour | `GET /exports/transactions.csv`, `POST /exports/my-data` |
| `live` (M2b) | Open WebSocket connections and the Postgres listener; no tables | `WS /live` |
| `system` | Health checks, public limits | `GET /health`, `/health/ready`, `/config` |
| `account` | Use cases that span `auth`, `profile`, `preferences` and `transactions`: sign-up, who am I, delete account (rows at once through `ON DELETE CASCADE` from `users`; receipts and photos by the `account.delete_files` job, with a daily `account.sweep_files` for the last two days' deletions). It sits above them because they need `CurrentUser` from `auth`, so `auth` cannot import them back | `POST /auth/sign-up`, `GET /auth/me`, `GET /auth/google/callback` (finds, links or creates the account), `DELETE /auth/me` (password and the typed word DELETE) |

All routes are under `/api/v1`. Every route requires a session except the public list in `SECURITY.md` §1.

## 6. Key flows

### 6.1 Manual transaction
1. The dialog form validates with the generated Zod schema `CreateTransactionBody`.
2. `useApiMutation(createTransaction)` posts to `/api/v1/transactions`.
3. Router: `CurrentUser`, rate limit, Pydantic `TransactionCreate` (extra fields forbidden).
4. Service (one transaction): check the category matches the type, the account belongs to the user, the date is between 01 Sep 2026 and today; take this month's budget levels through `WriteWatch.before`; insert and flush; `WriteWatch.after` compares levels and checks for a large expense (`DATA_MODEL.md` §4.5); commit.
5. Response: `TransactionSaved`, the created transaction with `breaches` (budgets that just reached near or over, each with its toast heading and text) and `large_expense`. Editing returns the same; restore returns the plain transaction. The client shows "Transaction saved" with Undo and a breach toast if needed, then `router.refresh()` so server components reload.

### 6.2 Statement import
```mermaid
sequenceDiagram
  participant U as Browser
  participant A as FastAPI
  participant S3 as Private storage
  participant DB as Postgres
  participant W as Worker
  U->>A: POST /api/v1/imports (multipart, ≤10 MB)
  A->>A: auth, rate limit, stream to temp file with byte cap, magic-byte check
  A->>S3: put object (random key, SSE)
  A->>DB: imports row (queued) + defer imports.extract(import_id)
  A-->>U: 202 {import_id}
  W->>S3: get object
  W->>W: parse with limits → normalise → classify type → categorise → dedupe
  W->>DB: import_rows, status=ready (or needs_password / failed)
  W->>S3: delete object (finally)
  U->>A: GET /imports/{id} every 1.5 s (TanStack Query polling)
  U->>A: PATCH rows (type, category, selected), then POST commit
  A->>DB: create transactions in one DB transaction, return breaches
```
- Encrypted PDF: the worker sets `needs_password`; the user posts the password to `/imports/{id}/password`; the API encrypts it (AES-256-GCM) into the deferred job's arguments; the worker decrypts in memory; the job row is deleted on completion. The password is never stored in a table or logged. Because the file is deleted only after a successful read or a final failure, a `needs_password` import keeps its object until the password arrives or the 24 h lifecycle rule removes it.
- Nothing becomes a transaction until the user saves on the review screen.
- Rows dated before 01 Sep 2026 are skipped and counted.
- Cancel sets `cancelled`; the worker checks status between stages and stops.

### 6.3 Wallet View
`app/(app)/wallet/page.tsx` (server component) reads the period from search params and calls `GET /api/v1/wallet/summary` via `serverApi()`. The API runs one aggregate query (sums by type and category for the period, the previous one and everything before each), passes the sums to `wallet/domain/`, and returns ready-to-draw values in paise, with the dates that the arrows lead to. The web formats and draws; it does no maths.

### 6.4 Budget alerts
`alerts/domain/engine.py` takes a budget, its month spend, the previous 3 months' over/under history, the threshold and the month's days (from `today`), and returns the alert state. `alerts/domain/copy.py` writes both the humorous and the serious text; `GET /alerts` sends both, with the bell count, and the web shows the one the preference picks. After a write, `alerts.BudgetWatch` compares levels (`alerts/domain/breach.py`) and sends each breach's heading with only the text in the person's tone. Both read the month through `budgets.month_usage`.

### 6.5 Live sync across devices (M2b)
1. A service that changes user data, or ends a session, calls `notify_user_changed(session, user_id)` (`core/live_sync.py`) inside its transaction. Postgres delivers a `NOTIFY` only if that transaction commits, so a rolled-back write never signals. The worker uses the same function.
2. Each API replica keeps one dedicated `LISTEN` connection (direct to Postgres, not through a transaction-mode pooler) and passes the signal to that user's open sockets (`modules/live`).
3. A socket sends two words: `changed`, and `alive` every 30 seconds. It never carries amounts, descriptions or ids. On `changed` the client calls `router.refresh()` and invalidates TanStack queries (`useRefreshAll()`), so data always comes through the normal, authorised API. A hidden tab waits and does this once, when it is shown.
4. Signals can be missed while a device is offline or the listener reconnects. So the first message on every connection is `changed`, sent once the socket can hear signals. The client reconnects with backoff, and also when it has heard nothing for 70 seconds. A replica whose listener drops closes its sockets and refuses new ones until it listens again.
5. A refused handshake gives the browser no reason, so the client then asks `/auth/me`, and leaves for sign-in if the session has ended.
6. Live sync is an extra: if the socket is down, the app still works and shows fresh data on the next load.

Security rules for the connection are in `SECURITY.md` §8.

## 7. Data and caching
- **No server-side cache of totals.** Totals are read from Postgres, so they are never out of date after a write. §10 says when to revisit this.
- User data responses send `Cache-Control: private, no-store`. Next.js pages that show user data are dynamic.
- After a mutation, the client calls `router.refresh()` (and invalidates TanStack queries) so server components refetch.
- The category list is static and cacheable.
- Aggregations happen in SQL; no N+1 loops.

## 8. Configuration
- API: `core/config.py` (`Settings` from pydantic-settings) loads and validates env at startup; the process exits if anything is missing.
- Web: `src/lib/env.ts` validates server env with Zod; only `NEXT_PUBLIC_*` values reach the browser.
- Limits and constants: `core/limits.py` (API). The web reads limits it needs for hints (e.g. max upload size) from `GET /api/v1/config`, so they are defined once.

## 9. Environments
| Env | Database | Storage | Notes |
|---|---|---|---|
| local | Docker Postgres | MinIO | Demo user (Ananya Iyer sample data, dated from 01 Sep 2026) |
| test | Testcontainers Postgres per session, transaction rollback per test | MinIO container | |
| staging | Managed Postgres | Private bucket | Same config shape as production |
| production | Managed Postgres in an India region, PITR, daily backups | Private bucket, SSE, 24 h lifecycle on `statements/` | Sentry on, `LOG_LEVEL=INFO` |

## 10. Scaling path (when needed, not before)
1. Monthly rollup table (`monthly_category_spend`) if aggregates slow down. Not needed at launch: the M6 load test (below) found the queries fast with five years of data. Run `make load-test` again before adding one.
2. More worker replicas (Procrastinate locks jobs safely).
3. More API replicas behind Caddy (stateless; sessions are in Postgres).
4. Redis only if rate limiting or the rollup table in Postgres becomes a bottleneck. A cache of totals needs per-user keys and must be cleared on every write; a short TTL alone would show old totals.

## 11. Decisions log
| Date | Decision |
|---|---|
| 13 Dec 2026 | Two screens (Wallet View, Budget); Settings and Profile at sidebar bottom |
| 13 Dec 2026 | Sage design system; wordmark option D, app icon "s with smile" |
| 13 Dec 2026 | Transfer type for uploads and edits; manual entry offers Income and Expense only |
| 13 Dec 2026 | Money stored as integer paise |
| 13 Dec 2026 | No opening balances; Starting amount comes from recorded transactions only |
| 13 Dec 2026 | Earliest allowed transaction date 01 Sep 2026 |
| 13 Dec 2026 | Python backend (FastAPI, SQLAlchemy, Alembic) with a Next.js frontend; frontend client generated from OpenAPI |
| 16 Dec 2026 | Web stays on Next.js; a React Native (Expo) mobile app comes after launch and uses the same API |
| 16 Dec 2026 | No cache of totals for now; measure in M6, then add a rollup table or Redis only if needed |
| 16 Dec 2026 | Live sync across devices by WebSocket, built after M2, using Postgres `LISTEN`/`NOTIFY` |
| 16 Dec 2026 | Sign-in keeps opaque session tokens in an HttpOnly cookie; JWT considered and not used |
| 16 Dec 2026 | Email goes over SMTP (Mailpit locally) instead of the Resend SDK |
| 16 Dec 2026 | Sign-up never says whether an email already has an account, so it does not sign the person in (replaced on 29 Dec 2026) |
| 29 Dec 2026 | No email verification at sign-up: it creates the account and signs in, and says when an email is taken |
| 16 Dec 2026 | "Keep me signed in": ticked 30 days, unticked until the browser closes or 24 hours |
| 16 Dec 2026 | Google sign-in is built at the end of M1 and hidden until its keys are set |
| 18 Dec 2026 | joserfc in place of Authlib for Google sign-in: Authlib 1.9 has no type hints and deprecates its own JOSE and httpx modules in favour of joserfc, from the same author. The OpenID flow itself is two HTTP calls in `core/google.py` |
| 20 Dec 2026 | Accounts wait until after M2: the entry form hides its Account field, because nothing yet lets people create accounts |
| 20 Dec 2026 | Forms send amounts as rupee text (`"450.50"`), which the API parses into paise, so the web never converts money; responses carry `amount_paise` |
| 20 Dec 2026 | A transaction's category must fit its type through a foreign key on `(category_id, type)` to `categories (id, type)`, in place of a trigger |
| 20 Dec 2026 | Profile counts come from `GET /transactions/stats`, not `/profile`: transactions reads the profile's time zone, so profile cannot import transactions back |
| 20 Dec 2026 | Receipts belong to the `transactions` module, not their own: every transaction in a list says whether it has one, and two modules would have to import each other. The worker opens storage (`TaskResources.open_storage`) so the purge can delete receipt files |
| 20 Dec 2026 | The migration that creates `categories` also fills it, so every database (tests, CI, production) has them before a transaction is saved; a test keeps the table equal to the registry |
| 21 Dec 2026 | The edit form fills its amount box from `amount_paise` with `formatAmountInput()`, which writes the digits out (`45050` → `450.50`) without dividing; only fields that changed are sent back |
| 21 Dec 2026 | CSV export is fetched through the generated client, not a plain link, so a refusal (the 10-an-hour limit, an ended session) shows as a message instead of saving the error as a `.csv`. The fetcher returns any non-JSON success as a `File` named from `Content-Disposition` |
| 21 Dec 2026 | Undo for a deleted transaction runs from the mutation hook's own callbacks, which outlive the list: deleting the last transaction swaps the card for the empty state, and Undo must still work |
| 21 Dec 2026 | Live sync has one signal, "changed", for data and sessions alike: each socket checks its session before passing it on, which also ends sockets that were signed out. A device hears its own writes too and refreshes twice; telling them apart would mean sending ids |
| 21 Dec 2026 | A socket belongs to the session token it opened with, not the session: changing the password swaps the token in case it was stolen, so sockets opened with the old one end. The person's own device reconnects with its new cookie |
| 21 Dec 2026 | A month or week that is not over is compared with the same days of the one before, never with all of it, so the first days of a month do not look like a fall in spending (`DATA_MODEL.md` §4.1) |
| 21 Dec 2026 | `GET /wallet/summary` returns dates, flags and tenths of a percent, not labels: the web already formats dates in `format.ts`, and the arrows' dates come from the API so the web works out no dates |
| 22 Dec 2026 | The emergency fund is saved with `PUT` of all four inputs, since the card auto-saves its whole state. Amounts may be zero (`SavingsAmount`). Saving the values already saved neither writes nor signals other devices, so auto-save repeats stay quiet |
| 22 Dec 2026 | pip-audit ignores Pillow CVE-2026-137940 until 05 Jan 2027: no fixed release exists yet. The exception ends by itself, so CI fails again if it is forgotten (`SECURITY.md` §11) |
| 22 Dec 2026 | Wallet View's figures sit in a `Suspense` keyed by the period's address, so a new period shows skeletons (`loading.tsx` shows only on first arrival), while `router.refresh()` after a save or a live-sync signal keeps the key and updates in place. A period the API refuses (an old or edited link) redirects to `/wallet` |
| 22 Dec 2026 | The spend split bar is an SVG stretched over the period's paise (`viewBox` width = their sum), so it needs neither inline styles nor division |
| 22 Dec 2026 | The donut is drawn with **d3-shape** (`pie` with `sort(null)`, `arc`), the chart library chosen above, added in M3. Its angles divide paise, which is drawing geometry only: every amount and percentage a person reads comes from the API |
| 22 Dec 2026 | The category detail panel asks for the period the summary resolved (`paramsOf(period)`), not the page's address, so both name the same days even across midnight |
| 22 Dec 2026 | The donut has no list of categories beside it (the user's choice): a category's name and amount show in the hole only on hover or keyboard focus. To keep it usable without a mouse, each slice is a focusable button named with its figures, rather than the chart being one image |
| 22 Dec 2026 | The emergency fund card saves 600 ms after typing stops or at once on blur, each set of values once, in order (`inOrder`). It shows only the result the API returns. A refresh that brings back the card's own save changes nothing; one that brings a change from another device replaces the inputs unless something typed here is still unsent |
| 22 Dec 2026 | The card's inputs also get their saved values as `defaultValue`, so the server's HTML shows them before the page hydrates (React Hook Form fills uncontrolled inputs only on the client) |
| 23 Dec 2026 | Budgets are saved with `PUT`: the overall budget whole (amount, period, start date), the shared category period on its own, and each category budget at `/budgets/categories/{category id}`, added or changed by the same call. Saving what is already saved neither writes nor signals other devices |
| 23 Dec 2026 | Budgets keep no history: a month's budget is always worked out from today's amounts, so changing a budget also changes how earlier months compare with it (Budget vs actual, and in M4's alerts "over in 2 of the last 3 months"). *Replaced the same day: budgets keep their history (below).* |
| 23 Dec 2026 | The overall budget's start date is saved and shown, but no figure uses it yet: neither the spec nor the design says what it changes. *Replaced the same day: the start date counts (below).* |
| 23 Dec 2026 | The Budget page's months follow the Wallet View's month filter (`wallet/domain/period.py`, exported from `wallet`): the same bounds, the same partial current month and the same arrows. `budgets` imports `wallet`, never the other way |
| 23 Dec 2026 | Budgets keep their history (the user's choice): every change is a row dated with the user's day, in `overall_budget_changes`, `category_period_changes` and `category_budget_changes`. A month uses the changes in effect at its end, so raising a budget today leaves last month's "over" as it was. Separate tables, so saving one never copies the others forward |
| 23 Dec 2026 | The overall budget's start date counts (the user's choice), each change's for that change: a month uses the latest change saved by its end that has started by then, so a budget planned for next month leaves the current one in force, and a month that ends before the first budget's start date has none. A first budget's earlier start date takes it back to that date. Category budgets count from the month they were added. Removing one is a dated change too, so earlier months keep it |
| 23 Dec 2026 | Breaches come back from transaction writes through a port: `transactions` defines `WriteWatch` (before the write, after the flush, same database transaction) and the `breaches` response types, `alerts` implements it as `BudgetWatch`, and `app_factory` puts it on `app.state.write_watch`. `alerts` reads spending through `transactions` and `budgets`, so `transactions` cannot import it |
| 23 Dec 2026 | A breach is a rise in spending level (under, near, over), not a change of alert state, so a budget already `repeat` still reports going over (`DATA_MODEL.md` §4.5). Create and edit report breaches; restore (Undo) does not |
| 23 Dec 2026 | `GET /alerts` sends both the humorous and the serious text, so the humour switch changes the cards at once while the preference saves; breach toasts get only the text in the person's tone. The web builds the facts line from the figures |
| 29 Dec 2026 | No rollup table or cache at launch. M6 load test (`make load-test`): 200 people with data from Sep 2026 to Aug 2031 (the clock moved there), 10 of them heavy at about 9,000 transactions each, 376,000 rows in all with 3% deleted. At 50 people making about one request a second each, on one API process, every page read's p95 was 27–49 ms in five runs (target 300 ms), and heavy users were no slower than others. On 29 Dec the same laptop ran about a third slower throughout, seeding included: one run missed the target (budgets p95 532 ms), the next met it (worst 214 ms). The slowdown was the same for every read, light or heavy, so it was the machine, not the data. Measure on the production host before launch. Without pauses one process served about 167 requests a second, with every read slowing equally, so no single query stands out; the load driver shared the machine, so this is a floor, not the ceiling. A heavy user's full export takes about 4 s; ten at once delay other requests by up to 0.7 s |
