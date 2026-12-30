#!/bin/sh
# The load test (wallet_load.py) on a throwaway database, spendnice_load, next to the local one.
# Run from the repo root with the stack up: `make load-test`. It never touches `spendnice`.
# It builds the API image first, so it measures the working tree. A mounted src/ would be
# slower on Windows and macOS and skew the numbers.
set -eu

docker compose build api

LOAD_DB=spendnice_load
OWNER_URL="postgresql+asyncpg://spendnice_owner:spendnice@db:5432/$LOAD_DB"
APP_URL="postgresql+asyncpg://spendnice_app:spendnice@db:5432/$LOAD_DB"

# A fresh database each run, with the same roles and grants as docker/postgres/init.sql.
docker compose exec -T db psql -v ON_ERROR_STOP=1 -U postgres -d postgres <<SQL
DROP DATABASE IF EXISTS $LOAD_DB WITH (FORCE);
CREATE DATABASE $LOAD_DB OWNER spendnice_owner;
\c $LOAD_DB
ALTER SCHEMA public OWNER TO spendnice_owner;
REVOKE ALL ON SCHEMA public FROM PUBLIC;
GRANT USAGE ON SCHEMA public TO spendnice_app;
ALTER DEFAULT PRIVILEGES FOR ROLE spendnice_owner IN SCHEMA public
    GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO spendnice_app;
ALTER DEFAULT PRIVILEGES FOR ROLE spendnice_owner IN SCHEMA public
    GRANT USAGE, SELECT ON SEQUENCES TO spendnice_app;
SQL

# As root, only to add time-machine (a locked dev dependency) to this throwaway container.
docker compose run --rm --no-deps -T --user 0 \
  -v "$(pwd -W 2>/dev/null || pwd)/apps/api/tests:/work/tests:ro" \
  -e ENV=local \
  -e DATABASE_MIGRATION_URL="$OWNER_URL" \
  -e DATABASE_URL="$APP_URL" \
  api sh -eu -c "
    uv pip install --quiet --python /opt/venv/bin/python time-machine==3.6.0
    alembic upgrade head
    cd /work
    DATABASE_URL='$OWNER_URL' python -m tests.load.wallet_load seed
    python -m tests.load.wallet_load serve > /tmp/serve.log 2>&1 &
    until python -c 'import urllib.request; urllib.request.urlopen(\"http://127.0.0.1:8100/api/v1/health\")' 2>/dev/null; do sleep 1; done
    python -m tests.load.wallet_load drive
    echo \"Slow queries logged by the API: \$(grep -c db.slow_query /tmp/serve.log || true)\"
    grep db.slow_query /tmp/serve.log | sort | uniq -c | sort -rn | head -10 || true
  "

docker compose exec -T db psql -U postgres -d postgres -c "DROP DATABASE IF EXISTS $LOAD_DB WITH (FORCE);"
