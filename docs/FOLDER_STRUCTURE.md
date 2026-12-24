# Folder structure

Put every file where this map says. If something has no obvious home, add it here in the same change.

```text
spendnice/
├── CLAUDE.md                        # Root rules (Claude Code reads every session)
├── README.md                        # Human setup guide
├── Makefile                         # setup, dev, migrate, migration, seed, api-client, lint, test, e2e, check
├── docker-compose.yml               # db (Postgres), minio, create-bucket, migrate, api, worker, web, caddy
├── docker-compose.prod-check.yml    # overlay: run the production images locally and in CI
├── Caddyfile                        # /api/* -> api:8000, /* -> web:3000, security headers
├── openapi.json                     # Exported API contract (generated; committed so CI can diff it)
├── .claude/settings.json            # Claude Code permissions (blocks reading .env files)
├── .github/workflows/ci.yml
├── docs/                            # This folder
│   └── design/LOGO.md               # logo spec; the files are in apps/web/public/brand/
├── docker/                          # files mounted into containers
│   ├── postgres/init.sql            # the two DB roles (also used by the API tests)
│   └── minio/                       # start.sh (encryption key), create-bucket.sh (bucket, 24 h lifecycle)
├── lefthook.yml                     # pre-commit hooks
├── e2e/                             # Playwright tests across web + api
│   ├── playwright.config.ts
│   ├── tests/                       # one spec per user flow
│   └── fixtures/statements/         # anonymised sample statements (CSV, XLSX, XLS, PDF, locked PDF)
│
├── apps/api/                        # ── Python backend ──
│   ├── CLAUDE.md
│   ├── pyproject.toml               # deps, ruff, mypy, pytest, import-linter config
│   ├── uv.lock
│   ├── .env.example
│   ├── Dockerfile
│   ├── alembic.ini
│   ├── alembic/
│   │   ├── env.py                   # async engine, imports spendnice.db.models for autogenerate
│   │   ├── sql/                     # SQL run by migrations (the job queue schema)
│   │   └── versions/                # migrations, never edited once applied
│   ├── src/spendnice/
│   │   ├── main.py                  # entry point: app = create_app(get_settings())
│   │   ├── app_factory.py           # create_app(): middleware, exception handlers, routers (reads no env)
│   │   ├── api.py                   # mounts every module router under /api/v1
│   │   ├── core/                    # infrastructure; must not import modules
│   │   │   ├── config.py            # Settings (pydantic-settings)
│   │   │   ├── limits.py            # sizes, row caps, timeouts, EARLIEST_TRANSACTION_DATE
│   │   │   ├── db.py                # async engine, session factory, DbSession dependency
│   │   │   ├── errors.py            # AppError + subclasses + ErrorCode
│   │   │   ├── error_handlers.py    # FastAPI exception handlers → error envelope
│   │   │   ├── logging.py           # structlog setup, redaction, get_logger
│   │   │   ├── request_context.py   # contextvars: request_id, user_id
│   │   │   ├── middleware.py        # request id, access log, error boundary, body size guard
│   │   │   ├── security.py          # password hashing (pwdlib), token generation and hashing
│   │   │   ├── csrf.py              # Origin / Sec-Fetch-Site check for unsafe methods
│   │   │   ├── rate_limit.py        # Postgres sliding-window limiter + RateLimit dependency
│   │   │   ├── money.py             # parse_inr, mul_ratio, percent_of, round_half_up
│   │   │   ├── dates.py             # today_for(user), month_range, week_range, days_in_month
│   │   │   ├── storage.py           # put_private, open_stream, delete, signed_get_url; Store dependency
│   │   │   ├── uploads.py           # received_file: a request body read with a byte cap
│   │   │   ├── urls.py              # API_PREFIX, for code that writes its own URLs
│   │   │   ├── google.py            # Google OpenID Connect: authorisation URL, code exchange, ID token checks
│   │   │   ├── crypto.py            # AES-256-GCM encrypt/decrypt with key ids
│   │   │   ├── file_types.py        # magic-byte sniffing and allowlists
│   │   │   ├── csv_safe.py          # CSV writer with formula-injection escaping
│   │   │   ├── mailer.py            # SMTP sender; worker only
│   │   │   ├── email_template.py    # the one email layout, HTML and text
│   │   │   ├── audit.py             # audit_events table, record_audit_event(), Client dependency
│   │   │   ├── breached_passwords.py  # Have I Been Pwned lookup
│   │   │   ├── live_sync.py         # notify_user_changed(): Postgres NOTIFY inside the write's transaction
│   │   │   ├── validators.py        # shared input types: Email, FullName, passwords; later INR amounts, date range
│   │   │   └── tasks.py             # task_with_context: args validation, log context, retries
│   │   ├── db/
│   │   │   ├── base.py              # DeclarativeBase, naming convention, common columns
│   │   │   └── models.py            # imports every module's models (for Alembic)
│   │   ├── modules/
│   │   │   ├── auth/                # router, schemas, repository, models, deps.py (CurrentUser)
│   │   │   │   ├── service.py       # accounts and sessions
│   │   │   │   ├── link_service.py  # verify, resend, forgot, reset
│   │   │   │   ├── password_service.py  # change password
│   │   │   │   ├── email_service.py # change email, confirm the new one
│   │   │   │   ├── google_service.py  # Google flow cookie, linking a Google identity
│   │   │   │   ├── tasks.py         # auth.send_email
│   │   │   │   └── domain/          # session_rules.py, emails.py (what each email says)
│   │   │   ├── profile/             # photo.py: re-encode uploaded photos with Pillow
│   │   │   ├── preferences/
│   │   │   ├── categories/
│   │   │   │   ├── registry.py      # THE category list: id, name, type, colour token, icon, essential
│   │   │   │   ├── merchants.py     # known merchants and the category each suggests (entry suggestions, M5 categoriser)
│   │   │   │   └── models.py        # the categories table; its migration fills it from a copy of the registry
│   │   │   ├── accounts/            # after M2
│   │   │   ├── transactions/
│   │   │   │   ├── __init__.py      # public API
│   │   │   │   ├── router.py
│   │   │   │   ├── schemas.py
│   │   │   │   ├── service.py
│   │   │   │   ├── repository.py
│   │   │   │   ├── models.py        # transactions and attachments (receipts)
│   │   │   │   ├── receipts.py      # upload, replace, remove and download receipts
│   │   │   │   ├── watch.py         # WriteWatch: the port alerts uses to report breaches from saves
│   │   │   │   └── domain/          # normalise.py (also used by imports), rules.py, suggestions.py
│   │   │   ├── wallet/
│   │   │   │   └── domain/          # period.py, kpis.py, category_detail.py
│   │   │   ├── budgets/
│   │   │   │   └── domain/          # amount.py (budget for a month, usage, allocation, averages), history.py (which saved budget a month uses); months come from wallet's period.py
│   │   │   ├── alerts/
│   │   │   │   └── domain/          # engine.py (states, levels, month days), copy.py (text), breach.py (what a save set off)
│   │   │   ├── emergency_fund/
│   │   │   │   └── domain/          # calc.py, essentials.py
│   │   │   ├── imports/
│   │   │   │   ├── router.py  schemas.py  service.py  repository.py  models.py
│   │   │   │   ├── tasks.py         # imports.extract task
│   │   │   │   ├── parsers/         # csv_parser.py, xlsx_parser.py, xls_parser.py, pdf_parser.py → RawRow
│   │   │   │   ├── banks/           # generic.py, hdfc.py, icici.py, sbi.py adapters
│   │   │   │   └── domain/          # classify_type.py, categorise.py, dedupe.py (descriptions use transactions' normaliser)
│   │   │   ├── exports/             # CSV of transactions; full data export in M6
│   │   │   ├── live/                # WS /live: open sockets and the Postgres listener (no tables)
│   │   │   ├── account/             # sign-up, /auth/me, delete my account, export my data
│   │   │   └── system/              # /health, /health/ready, /config (public, no tables)
│   │   ├── worker/
│   │   │   ├── app.py               # entry point: the worker's Procrastinate App
│   │   │   ├── factory.py           # build_task_app(): imports module tasks; also used by the API to queue jobs
│   │   │   └── periodic.py          # purge jobs: rate limits, sessions, email links, audit events (1 year), import_rows (7 d), soft-deleted transactions (30 d)
│   │   └── scripts/
│   │       ├── create_env_files.py  # make setup: missing .env files with fresh keys
│   │       ├── export_openapi.py
│   │       └── seed_demo.py         # refuses to run in production
│   └── tests/
│       ├── conftest.py              # Testcontainers Postgres and MinIO, async client, log capture
│       ├── support.py               # helpers for tests: settings, databases, constants
│       ├── unit/<module>/           # domain tests (pytest + Hypothesis)
│       └── integration/<module>/    # endpoint + repository tests, cross-user tests
│
└── apps/web/                        # ── Next.js frontend ──
    ├── CLAUDE.md
    ├── package.json  pnpm-lock.yaml
    ├── .env.example
    ├── Dockerfile
    ├── next.config.ts
    ├── orval.config.ts              # input ../../openapi.json → src/api/generated
    ├── eslint.config.mjs  vitest.config.ts  tsconfig.json
    ├── public/brand/                # wordmark (light, dark), app icon, favicons
    └── src/
        ├── proxy.ts                 # Next.js 16 proxy: redirect to /sign-in if no session cookie, CSP nonce
        ├── instrumentation.ts       # validates env at startup
        ├── api/
        │   ├── index.ts             # the only import path for the client: `@/api`
        │   ├── fixtures.ts          # responses for tests, shared by features (alerts, budget vs actual)
        │   └── generated/           # Orval output. Never edit by hand
        ├── app/
        │   ├── layout.tsx  global-error.tsx  not-found.tsx
        │   ├── (auth)/              # sign-in, sign-up, forgot-password, reset-password, verify-email, confirm-email
        │   ├── (legal)/             # terms, privacy
        │   └── (app)/
        │       ├── layout.tsx       # loads /auth/me; Sidebar, TopBar, BottomTabs
        │       ├── error.tsx        # for every page here, inside the shell
        │       ├── page.tsx         # redirect('/wallet')
        │       ├── wallet/          # page.tsx, loading.tsx
        │       ├── budget/          # page.tsx, loading.tsx
        │       ├── settings/        # page.tsx, loading.tsx
        │       └── profile/         # page.tsx, loading.tsx
        ├── features/                # one folder per feature; import others only via index.ts
        │   ├── auth/                # SignIn, SignUp, CheckEmail, VerifyEmail, ForgotPassword, ResetPassword, SidePanel, VerifyEmailBanner
        │   ├── transactions/        # AddTransactionMenu (the one Add dialog and its Undo), opener.ts (opens it from anywhere), shower.ts (opens the Transactions card filtered to a category, from anywhere), AddTransactionButton, EntryData (what the forms need), TransactionFields (shared by add and edit), ManualEntry, ManualEntryForm, TransactionsCard, EditTransactionDialog, labels
        │   ├── imports/             # UploadDropzone, PasswordPrompt, ImportProgress, ReviewTable
        │   ├── wallet/              # PeriodFilter, BalanceBand (the KPIs), SpendSplitBar, ChangeChip, SpendDonut, CategoryPanel, WalletSkeleton, labels
        │   ├── emergency-fund/      # EmergencyFundCard (four inputs that save themselves, and the result), MonthsMeter
        │   ├── budgets/             # BudgetView (one month: stepper, overall budget, view-only past months), OverallBudgetForm, OverallSummary (the KPIs), BudgetSkeleton, AddressTabs (tabs kept in the address: Overall and Category-wise, Budget alerts and Budget vs actual), CategoryBudgets (the table, period and footnote), CategoryBudgetDialog (add and edit), MonthBars and CategoryComparison (Budget vs actual), Legend, labels
        │   ├── alerts/              # BudgetAlerts (the cards and the humour switch), AlertCard, CrossedBanner, AlertBell and AlertBadge (this month's count), saveAlerts (toasts after a save), labels
        │   ├── settings/            # Settings and its sections; each choice saves itself
        │   └── profile/             # Profile: details that turn into a form
        ├── components/
        │   ├── ui/                  # design-system primitives (see DESIGN_SYSTEM.md), such as Stepper (previous and next period, for Wallet View and Budget), IconButton, table.ts (tables that become cards on phones, or when their own box is narrow)
        │   ├── charts/              # Donut, BarChart
        │   ├── layout/              # Sidebar, TopBar, BottomTabs, PageHeader, PageSkeleton, ThemeButton, ThemeSync, LiveSync, ErrorCard, Providers
        │   └── category/            # CategoryIcon, CategoryTag (from the /categories response)
        ├── lib/
        │   ├── env.ts               # Zod-validated env
        │   ├── format.ts            # formatINR, formatDate, formatRange, formatFileSize (display only)
        │   ├── csp.ts               # the Content-Security-Policy
        │   ├── theme.ts             # theme cookie and <html data-theme>; useThemeChoice.ts also saves it to the account
        │   ├── session.ts           # the session cookie's name; useLeaveApp.ts clears everything when it ends
        │   ├── cookies.ts           # rememberChoice(): display choices the server can see (theme, sidebar)
        │   ├── toast.ts             # showToast(); drawn by components/ui/Toast
        │   ├── dates.ts             # todayIn(timeZone): a form's default date; the API still decides
        │   ├── download.ts          # saveFile(): save a file the API sent, such as a CSV export
        │   ├── useDebounced.ts      # a value once it stops changing, e.g. to suggest as someone types
        │   ├── api/
        │   │   ├── fetcher.ts       # Orval mutator: base URL, credentials, request id, error envelope; files come back as File
        │   │   ├── server.ts        # serverApi(), currentUser(): server-side calls forwarding cookie
        │   │   ├── mutation.ts      # useApiMutation(): toasts, field errors, refresh
        │   │   ├── formMutation.ts  # useFormMutation(): the same for a form, with its banner
        │   │   ├── form.ts          # formResolver(): generated schemas with the API's messages
        │   │   └── errors.ts        # ApiError type, applyFieldErrors()
        │   ├── useLiveSync.ts       # one WebSocket, refetch on signal and reconnect
        │   ├── useRefreshAll.ts     # load everything on screen again, after a save or a signal
        │   ├── useSavedPreference.ts # one preference that saves as it changes (Settings, the alerts' humour switch)
        │   ├── logger.ts            # pino (server only), same fields and redaction list as the API
        │   └── report-error.ts      # Sentry wrapper
        └── styles/
            ├── globals.css
            └── tokens.css           # Sage tokens (light + dark)
```

## Naming

| Thing | Convention | Example |
|---|---|---|
| Python modules and files | snake_case | `classify_type.py` |
| Python classes | PascalCase | `TransactionCreate`, `BudgetAlert` |
| Python tests | `test_<thing>.py`, mirroring `src` | `tests/unit/alerts/test_engine.py` |
| React component files | PascalCase | `SpendDonut.tsx` |
| Other TS files | kebab-case | `report-error.ts` |
| DB tables and columns | snake_case, plural tables | `category_budget_changes.amount_paise` |
| JSON fields in the API | snake_case (Orval keeps them; do not remap) | `amount_paise` |
| API paths | plural nouns, kebab-case, `/api/v1` | `/api/v1/emergency-fund` |
| Tasks | `module.verb` | `imports.extract` |
| Error codes | SCREAMING_SNAKE | `IMPORT_FILE_TOO_LARGE` |
| Log events | dotted, past tense | `transaction.created` |

## Where does this go?

- A formula about money, budgets, periods or alerts → API `modules/<module>/domain/`.
- Infrastructure used by two or more API modules → API `core/`.
- A UI piece used by two or more features → web `components/`; by one feature → `features/<feature>/`.
- A number that limits something → `core/limits.py` (the web reads it from `/api/v1/config`).
- A new table → SQLAlchemy model in the owning module's `models.py`, then an Alembic migration.
