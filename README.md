# Spendnice

A personal finance web app for people in India: record income and expenses, set budgets,
and see how many months your savings would cover. Importing bank statements comes after launch.

| Part | Stack |
|---|---|
| `apps/api` | Python 3.13, FastAPI, SQLAlchemy, Alembic, PostgreSQL, Procrastinate |
| `apps/web` | Next.js 16, TypeScript, Tailwind v4, Radix UI |
| `e2e` | Playwright tests across both |

The docs in [`docs/`](docs/) are the specification. Start with
[`ARCHITECTURE.md`](docs/ARCHITECTURE.md) and [`ROADMAP.md`](docs/ROADMAP.md).

## Set up

You need Docker, [uv](https://docs.astral.sh/uv/), Node.js 24, pnpm 12 and GNU Make.
On Windows, also Git for Windows; install Make with `winget install ezwinports.make` and restart
the terminal. Keep the repo out of OneDrive.

```bash
make setup    # dependencies, Git hooks, and .env files with fresh local keys
make dev      # the whole stack, with live reload
```

Open <http://localhost:8080>. Always use that address, not port 3000: Caddy puts the web app and
the API on one origin, as in production. API docs are at <http://localhost:8080/api/v1/docs>.

Emails never leave your machine: read them in Mailpit at <http://localhost:8025>.

`make setup` never overwrites an existing `.env` file.

## Everyday commands

| Command | What it does |
|---|---|
| `make check` | Lint, types and tests for both apps. Run it before calling anything done |
| `make e2e` | Playwright tests. The stack must be running |
| `make api-client` | Regenerate the web's API client after changing the API |
| `make migration m="add budgets"` | Create a migration from model changes. Read it before committing |
| `make seed` | Create a demo user, and print how to sign in as them |
| `make migrate` | Apply migrations (`make dev` also does this) |
| `make down` | Stop the stack and keep its data. `docker compose down -v` also deletes the data |

To try the production images locally, with their stricter security policy:

```bash
docker compose -f docker-compose.yml -f docker-compose.prod-check.yml up --build
```

## Ports

| Port | Service |
|---|---|
| 8080 | Caddy: the app |
| 3000, 8000 | Web and API directly |
| 5432 | Postgres |
| 9000 | MinIO (file storage) |
| 8025, 1025 | Mailpit: its web page, and SMTP |

If one is taken, `make dev` fails with "port is already allocated". On Windows, an installed
Postgres service often holds 5432: run `Stop-Service postgresql-x64-18` as administrator (use your
version's name).
