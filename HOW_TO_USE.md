# Spendnice: Claude Code starter docs (Python backend)

Copy everything except this file into the root of your new repository:

```text
your-repo/
├── CLAUDE.md                 ← root rules, loaded every session
├── .claude/settings.json     ← blocks Claude Code from reading .env files
├── apps/
│   ├── api/
│   │   ├── CLAUDE.md         ← Python/FastAPI rules, loaded when working in apps/api
│   │   └── .env.example
│   └── web/
│       ├── CLAUDE.md         ← Next.js rules, loaded when working in apps/web
│       └── .env.example
└── docs/
    ├── ARCHITECTURE.md  FOLDER_STRUCTURE.md  PRODUCT_SPEC.md  DATA_MODEL.md
    ├── SECURITY.md  ERROR_HANDLING_AND_LOGGING.md  CONVENTIONS.md
    └── DESIGN_SYSTEM.md  ROADMAP.md
```

Then start with milestone M0 from `docs/ROADMAP.md`:

> Read CLAUDE.md and docs/ROADMAP.md. Plan milestone M0. List the files you will create in apps/api and apps/web. Don't write code yet.

Stack: FastAPI + SQLAlchemy 2.0 + Alembic + PostgreSQL + Procrastinate (backend), Next.js 16 + TypeScript + Tailwind (frontend), Caddy in front. To change any of it, edit `docs/ARCHITECTURE.md` §2 and the CLAUDE.md files first.
