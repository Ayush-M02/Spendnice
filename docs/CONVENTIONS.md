# Code conventions

## 1. Python (apps/api)

- Python 3.13, managed with **uv**. Add dependencies with `uv add` (and say why in the PR).
- **ruff** for lint and format (rule sets: `E,F,W,I,N,UP,B,S,T20,SIM,RUF,ASYNC,PT,DTZ`), line length 100.
- **mypy --strict** passes. No `Any` except at library edges with a comment. Use `TypedDict`/dataclasses/Pydantic models, not loose dicts.
- Pydantic models for anything crossing a boundary (HTTP, jobs, settings). Frozen `@dataclass(slots=True)` for domain values.
- `async` everywhere in the request path. No blocking calls (`requests`, `time.sleep`, sync file or DB I/O) in async code; CPU-heavy work goes to the worker.
- Datetimes are timezone-aware (ruff `DTZ`). Transaction dates are `date`.
- Functions under 50 lines, files under 300. Split by responsibility.
- Public functions have a one-line docstring saying what, not how.

## 2. TypeScript (apps/web)

- `strict`, `noUncheckedIndexedAccess`, `exactOptionalPropertyTypes`. No `any`; no non-null `!` outside tests.
- API types come only from `src/api/generated`. Never hand-write a type that duplicates an API schema.
- Named exports (Next.js route files excepted). `@/` import alias.
- Server Components by default; `'use client'` only for interactive leaves.
- Tailwind classes with Sage tokens; variants with `cva`. No inline styles or hex colours.
- Accessibility: labels on every input, `aria-*` on custom controls, visible focus, Radix for dialogs, menus and tabs, charts with `role="img"` and a text summary.

## 3. Don't Repeat Yourself (one copy of everything)

| If you need… | The single source |
|---|---|
| Category names, colours, icons, essential flags | `api/.../categories/registry.py` → served by `GET /categories` |
| Money parsing and maths | `api/.../core/money.py` |
| Money and date **display** | `web/src/lib/format.ts` |
| Dates, today, month and week ranges | `api/.../core/dates.py` |
| Limits (sizes, row caps, earliest date, page size) | `api/.../core/limits.py` → served by `GET /config` |
| An input or output shape | the module's Pydantic `schemas.py` → generated into web types and Zod |
| A business formula | the module's `domain/` (see `DATA_MODEL.md` §4) |
| Error copy | `USER_MESSAGES` and `FieldMessage` in `core/errors.py` |
| Alert copy | `alerts/domain/copy.py` |
| Auth, validation, error mapping, logging around requests | `CurrentUser`, Pydantic, global handlers, middleware |
| Task wrapping (args, context, retries) | `core/tasks.py` |
| Buttons, cards, chips, dialogs, tables, amounts | `web/src/components/ui/*` |
| API calls, errors, toasts after mutations | `web/src/lib/api/*` |

Before adding a function, search for one (`rg "def parse_inr|formatINR"`). If something close exists, extend it with a parameter and a test instead of writing a second version. Duplicated logic found in review is a bug.

Do not abstract early: extract on the second real use, into the lowest layer that serves every caller.

## 4. Modules

- API modules have the same shape: `__init__.py`, `router.py`, `schemas.py`, `service.py`, `repository.py`, `models.py`, `domain/`, `tasks.py` (only if needed).
- **import-linter** contracts in `pyproject.toml`:
  - `spendnice.core` must not import `spendnice.modules`.
  - `spendnice.modules.*.domain` must not import `sqlalchemy`, `fastapi`, `spendnice.core.db` or `spendnice.core.storage`.
  - Modules have no import cycles. Importing a module other than through its `__init__` fails `tests/unit/test_architecture.py`, because import-linter cannot say that without listing every module.
- Web features: `src/features/<feature>/index.ts` is the only import path for other features (ESLint `no-restricted-imports`).
- Services take `session`, `user_id` and validated input; they never see `Request`, cookies or `UploadFile` (routers convert uploads to a temp-file path and metadata).

## 5. Database and migrations (Alembic)

- Change models → `make migration m="describe change"` → **read the generated file**: autogenerate misses some things (enum value changes, server defaults, renames show as drop + add, check constraints, extensions). Fix it by hand.
- Every migration has a working `downgrade()` unless it is data-destructive; then say so in the docstring.
- Data migrations are separate revisions from schema migrations and must be idempotent.
- One Alembic head on `main`. If two branches both add migrations, the second merges with `alembic merge` before merging the PR.
- Never edit a migration that has been applied anywhere shared (staging, production). Write a new one.
- CI runs `alembic upgrade head`, then `alembic check` (no pending model changes), then `alembic downgrade -1 && alembic upgrade head` on the newest revision.
- Production: migrations run as a release step with the migration DB role, before new app containers start. Prefer additive changes (expand, deploy, contract) so old and new code both work during a deploy.
- Naming convention for constraints is set in `db/base.py` so names are stable (`uq_%(table_name)s_%(column_0_name)s`, `fk_…`, `ix_…`, `ck_…`).
- Money columns end in `_paise` and are `BigInteger`. Every user-owned table has `user_id` with `ondelete="CASCADE"` and an index starting with `user_id`.
- No queries in loops; aggregate in SQL. Use `selectinload` deliberately; lazy loading is disabled (`lazy="raise"`).

## 6. API contract

- All routes under `/api/v1`. Plural nouns, kebab-case paths, snake_case JSON.
- Every route declares a response model and the error envelope in `responses=`.
- Stable `operation_id` per route (`transactions_create`) so generated function names do not churn.
- Breaking changes need a new version or a coordinated web change in the same PR.
- After any API change: `make api-client`; commit `openapi.json` and `apps/web/src/api/generated`. CI fails if they are stale.

## 7. Testing

| Layer | Tool | Required for |
|---|---|---|
| API domain | pytest + **Hypothesis** | Every function in `domain/`, with edge cases (zero budget, empty month, 31st, leap year, week across months, 01 Sep 2026 boundary) |
| API endpoints and repositories | pytest + httpx `AsyncClient` + Testcontainers Postgres | Each use case; a cross-user test per repository function; each error state |
| Parsers | pytest with fixture statements | Each bank adapter and file type, plus malicious files (zip bomb, XML bomb, fake extension, locked PDF) |
| Web components | Vitest + Testing Library | Forms (validation and server field errors), `Amount`, `AlertCard` states |
| User flows | Playwright (full stack) | Sign up and in, manual entry, upload → review → save, budgets and alerts, emergency fund, delete with undo, export, theme |

- Test names state behaviour: `test_marks_repeat_when_over_in_two_of_last_three_months`.
- Factories (polyfactory) for data; no shared mutable fixtures. Each test runs in a rolled-back transaction.
- Freeze time by passing `today` into domain functions; use `time-machine` only at the edges.
- Statement fixtures are anonymised; never commit a real statement.
- Coverage floor: 90% for `domain/`, 80% overall.

## 8. Git and pull requests

- Branches `feat/…`, `fix/…`, `chore/…`, `docs/…`. Conventional commits: `feat(budgets): add category budget endpoint`.
- One concern per PR, ideally under 400 changed lines (generated files excluded).
- PR description: what and why, screenshots for UI (light and dark, phone and desktop), migration notes, new dependencies with reasons.
- CI must pass: api lint/types/imports/tests/audit, web lint/types/tests/audit, Alembic checks, generated-client check, Playwright smoke.

## 9. Comments and docs

- Code says what; comments say **why** (a spec rule, a bank quirk, a security reason), linking the doc: `# DATA_MODEL.md §4.4`.
- When behaviour changes, update `docs/` in the same PR.

## 10. Lint rules that enforce our rules

- API: ruff `T20` (no print), `S608` (no SQL strings), `S` (bandit), `DTZ` (aware datetimes), banned-api for `datetime.now`/`date.today` outside `core/`. Ruff cannot ban builtins, so `float` in `modules/**` is caught by `tests/unit/test_architecture.py`.
- Web: `no-console`, ban `dangerouslySetInnerHTML`, ban `toFixed`/`toLocaleString` outside `lib/format.ts`, ban `fetch(` outside `lib/api/`, ban imports from `api/generated` internals other than its index.
- Pre-commit (lefthook): ruff format + check, eslint, prettier on staged files.
