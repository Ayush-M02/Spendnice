# Used by the api, worker and migrate services.
FROM ghcr.io/astral-sh/uv:0.13.13 AS uv

FROM python:3.13.17-slim-trixie AS base
COPY --from=uv /uv /bin/uv
ENV UV_PROJECT_ENVIRONMENT=/opt/venv \
    UV_LINK_MODE=copy \
    UV_COMPILE_BYTECODE=1 \
    UV_PYTHON_DOWNLOADS=never \
    PATH=/opt/venv/bin:$PATH \
    PYTHONUNBUFFERED=1
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN --mount=type=cache,target=/root/.cache/uv uv sync --locked --no-dev --no-install-project

# Source is installed in place, so `docker compose watch` can sync edits into it.
FROM base AS dev
RUN useradd --uid 10001 --no-create-home app && chown app /app
COPY --chown=app . .
RUN --mount=type=cache,target=/root/.cache/uv uv sync --locked --no-dev
USER app
EXPOSE 8000
CMD ["fastapi", "dev", "--host", "0.0.0.0", "src/spendnice/main.py"]

FROM base AS build
COPY . .
RUN --mount=type=cache,target=/root/.cache/uv uv sync --locked --no-dev --no-editable

# Runs with a read-only filesystem. Set FORWARDED_ALLOW_IPS to the proxy's address.
FROM python:3.13.17-slim-trixie AS production
ENV PATH=/opt/venv/bin:$PATH PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
RUN useradd --uid 10001 --no-create-home app
WORKDIR /app
COPY --from=build /opt/venv /opt/venv
COPY alembic.ini ./
COPY alembic ./alembic
USER app
EXPOSE 8000
CMD ["uvicorn", "spendnice.main:app", "--host", "0.0.0.0", "--port", "8000", "--no-access-log", "--ws-max-size", "65536"]
