#!/bin/sh
set -eu

: "${MENIO_DATABASE_URL:?MENIO_DATABASE_URL is required}"
: "${MENIO_S3_ENDPOINT:?MENIO_S3_ENDPOINT is required}"
: "${R2_BUCKET:?R2_BUCKET is required}"
: "${R2_ACCESS_KEY_ID:?R2_ACCESS_KEY_ID is required}"
: "${R2_SECRET_ACCESS_KEY:?R2_SECRET_ACCESS_KEY is required}"

# Не передаём URL с паролем в pg_dump: ошибка не должна печатать секрет.
REST="${MENIO_DATABASE_URL#*://}"
USERINFO="${REST%%@*}"
HOSTQUERY="${REST#*@}"
PGUSER="${USERINFO%%:*}"
PGPASSWORD="${USERINFO#*:}"
PGHOST="${HOSTQUERY%%/*}"
DBPART="${HOSTQUERY#*/}"
PGDATABASE="${DBPART%%\?*}"
# pg_dump идёт на direct endpoint, не через transaction pooler Neon.
PGHOST="${PGHOST/-pooler/}"
export PGPASSWORD PGSSLMODE=require

STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
FILE="/tmp/menio-${STAMP}.dump.gz"

pg_dump \
  --host "$PGHOST" \
  --username "$PGUSER" \
  --dbname "$PGDATABASE" \
  --no-password \
  --format=custom \
  --no-owner \
  --no-acl \
  --file "/tmp/menio-${STAMP}.dump"

gzip -9 "/tmp/menio-${STAMP}.dump"

export AWS_ACCESS_KEY_ID="$R2_ACCESS_KEY_ID"
export AWS_SECRET_ACCESS_KEY="$R2_SECRET_ACCESS_KEY"
export AWS_DEFAULT_REGION="auto"

aws s3 cp "$FILE" "s3://${R2_BUCKET}/${STAMP}.dump.gz" \
  --endpoint-url "$MENIO_S3_ENDPOINT" \
  --only-show-errors

rm -f "$FILE"
echo "backup uploaded: s3://${R2_BUCKET}/${STAMP}.dump.gz"
