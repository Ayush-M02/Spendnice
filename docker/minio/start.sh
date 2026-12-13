#!/bin/sh
# MinIO refuses server-side encryption without a key. Make one on first run and keep it in the
# volume beside the data it protects, so there is no key in the repo. Local use only.
set -eu
mkdir -p /state/data
if [ ! -s /state/kms.key ]; then
    printf 'local:%s' "$(head -c 32 /dev/urandom | base64)" > /state/kms.key
fi
MINIO_KMS_SECRET_KEY="$(cat /state/kms.key)"
export MINIO_KMS_SECRET_KEY
exec minio server /state/data
