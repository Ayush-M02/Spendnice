# Build order

Build in this order. Launch comes after M6; M5 moved after launch. Each milestone ends with `make check` green and a short demo. Give Claude Code one milestone (or one bullet) at a time and ask it to plan first. Within a milestone, build the API part with tests, run `make api-client`, then build the UI.

## M0 — Foundations
- Monorepo skeleton: `apps/api` (uv, FastAPI, ruff, mypy, import-linter, pytest), `apps/web` (Next.js 16, pnpm, ESLint, Vitest), `e2e/` (Playwright), Makefile, CI workflow.
- `docker-compose.yml` (Postgres, MinIO, api, worker, web, Caddy) and `Caddyfile` with security headers.
- API core: `config`, `db` (async engine, `DbSession`), `db/base.py` naming convention, Alembic setup (async `env.py`, migration role), `errors` + `error_handlers`, `logging` (structlog + redaction), `request_context`, `middleware`, `csrf`, `rate_limit`, `money`, `dates`, `limits`, `storage`, `crypto`, `file_types`, `csv_safe`, `core/tasks.py`, Procrastinate app, `/health` and `/config` — each with tests.
- Web core: `env.ts`, `format.ts`, `lib/api/*` (Orval mutator, `serverApi`, `useApiMutation`), Orval config, `tokens.css` + Tailwind theme + DM Sans, theme switching without flash, `proxy.ts` with CSP nonce.

## M1 — Auth and shell
- API: users, sessions, auth tokens; sign-up, sign-in, sign-out, verify email, forgot/reset password, `GET /auth/me`, `CurrentUser`, lockout, breached-password check, audit events.
- Web: auth pages, app shell (sidebar, top bar, bottom tabs), Add transaction menu and bell (stubbed).
- Profile and preferences (API + Settings and Profile screens), defaults created at sign-up.
- Profile photo and changing email, both on the Edit profile form.
- Google sign-in, last. Its buttons stay hidden until the keys are set.

## M2 — Transactions
- API: category registry, a migration that fills the categories table, `GET /categories`; transactions CRUD, filters, search (pg_trgm), soft delete + restore; attachments; CSV export.
- Web: manual entry dialog, edit dialog, Transactions card (search, filters, sort, pagination), delete with Undo, export.
- Until M3 added the period filter, Wallet View showed the Transactions card (or the empty state with **Add a transaction**) listing every transaction. Since M3 the card lists the chosen period's. Profile shows transactions recorded and months tracked.

- Accounts (and the entry form's Account field) wait until after M2 (decided 20 Dec 2026).

## M2b — Live sync across devices
- API: `core/live_sync.py` (`notify_user_changed`), `live` module (`WS /live`, Postgres listener), connection rules from `SECURITY.md` §8; signal from transaction, profile, preference, password, email and session writes. Tests: cross-user, wrong `Origin`, revoked session, rolled-back write.
- Web: one connection in the app shell that refetches on a signal and on reconnect, without losing a half-filled form.
- Playwright: an expense added in one browser appears in a second one without a reload.
- Built 21 Dec 2026. Later milestones call `notify_user_changed` from every new write (budgets, emergency fund, import commit), and add it to `tests/integration/live/test_live.py`.

## M3 — Wallet View
- API: `wallet/domain/period.py` and `kpis.py`, `GET /wallet/summary`, category detail; emergency fund endpoints and essentials suggestion.
- Web: period filter (URL state), KPI row and split bar, category donut with icons and detail panel, emergency fund card (auto-save), empty state, skeletons.
- Built in five PRs: wallet API, emergency fund API, period filter with the KPIs (22 Dec 2026), donut with its detail panel (22 Dec 2026), emergency fund card (22 Dec 2026), plus a follow-up for **See all in history**. M3 is complete once these are merged. The empty state's **Upload a statement** button waits for M5.

## M4 — Budget
- API: budget settings, category budgets, budget vs actual, alert engine + copy (humorous and serious), breach detection returned from writes.
- Web: overall budget form + KPIs, category budgets table and dialog, alert cards with humour toggle, Budget vs actual tab, breach toast, bell count and nav badge.
- Built in six PRs: budgets API (23 Dec 2026); budget history and start date (23 Dec 2026); alerts API with `breaches` from writes (23 Dec 2026); Budget page with the month stepper and overall budget (24 Dec 2026); category tab and dialog (24 Dec 2026); alerts, Budget vs actual, breach toast, bell and badge (24 Dec 2026). M4 is complete once these are merged.

## After M4
- Transactions lost their description (24 Dec 2026): manual entry asks for amount, category, payment method and date only, receipts are added by editing, and the list has no Description column or search. The columns stay for statement imports, which use the bank's text to spot duplicates.

## M6 — Hardening and launch
- Export my data and Delete my account (re-auth); audit review.
- Planned as five PRs: account data API, export and delete (28 Dec 2026); Settings UI for both (28 Dec 2026); security and audit review with malicious-file tests and the load test (29 Dec 2026); Sentry, alerts and the privacy notice; deploy, backups and a restore test.
- Security review (`SECURITY.md` §14), malicious-file tests for receipts and profile photos, load test Wallet queries with 5 years of data (this decides whether totals need a rollup table or cache, `ARCHITECTURE.md` §10). Done: see the launch review in `SECURITY.md` §14; no rollup table or cache (`ARCHITECTURE.md` §11, 29 Dec 2026).
- Sentry, alerts, backups and restore test, production deploy with a migration release step, privacy notice.

## After launch
- Statement import: M5, below.
- Mobile app in `apps/mobile/` (React Native with Expo) on the same API. Agree its sign-in design first (`SECURITY.md` §2).

## M5 — Statement import (after launch)
- Moved after launch (28 Dec 2026): the launch version shows **Upload file** as Coming soon (PRODUCT_SPEC.md §5.2). It keeps the name M5, which code and docs refer to; the nullable description columns, `merchants.py` and the `bank_upload` source wait for it. Once imports keep the bank's text, Export my data must include it.
- API: upload route (streamed byte cap, magic bytes), storage, imports and import_rows, `imports.extract` task with timeouts and limits, parsers (CSV, XLSX, XLS, PDF with password), generic adapter then HDFC, ICICI, SBI; type classification, categorisation rules, dedupe, skip rows before 01 Sep 2026, review edits, commit, cancel, periodic purges.
- Web: upload dropzone, password prompt, progress steps (polling), review table, all error states.

## Prompts that work well with Claude Code
- "Read docs/PRODUCT_SPEC.md §5.1 and docs/ARCHITECTURE.md §6.1. Plan manual entry across apps/api and apps/web: list the files to create or change. Don't write code yet."
- "Implement the API part. Write the domain and integration tests first (including a cross-user test), then the code. Run make check, then make api-client."
- "Now build the UI on the generated client. Add a Playwright test for the flow."
- "Review this branch against docs/SECURITY.md and docs/CONVENTIONS.md §3 (no duplicated logic). List issues, then fix them."
