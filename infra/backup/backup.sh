#!/usr/bin/env bash
# Ежедневный бэкап Postgres в S3-совместимое хранилище.
# Retention 30 дней задаётся lifecycle-правилом бакета (см. README.md).
set -euo pipefail

: "${DATABASE_URL:?DATABASE_URL is required}"
: "${BACKUP_S3:?BACKUP_S3 is required, e.g. s3://menio-backups/postgres}"

STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
FILE="/tmp/menio-${STAMP}.dump"

pg_dump "$DATABASE_URL" \
  --format=custom \
  --no-owner \
  --no-acl \
  --file "$FILE"

aws s3 cp "$FILE" "${BACKUP_S3%/}/${STAMP}.dump" --only-show-errors
rm -f "$FILE"

echo "backup uploaded: ${BACKUP_S3%/}/${STAMP}.dump"
