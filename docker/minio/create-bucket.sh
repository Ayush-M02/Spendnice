#!/bin/sh
# Private bucket, with the 24-hour backstop for statements (SECURITY.md §5). Safe to run again.
set -eu
mc alias set local http://minio:9000 "$MINIO_ROOT_USER" "$MINIO_ROOT_PASSWORD" > /dev/null
mc mb --ignore-existing --region ap-south-1 "local/$BUCKET"
# `import` replaces the whole configuration; `rule add` would pile up duplicates.
mc ilm rule import "local/$BUCKET" <<'JSON'
{"Rules": [{"ID": "expire-statements", "Status": "Enabled",
            "Filter": {"Prefix": "statements/"}, "Expiration": {"Days": 1}}]}
JSON
