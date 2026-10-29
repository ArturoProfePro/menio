#!/usr/bin/env bash
# Деплой одной командой. Окно: 03:00–09:00 по TZ тенанта.
set -euo pipefail

TENANT_TZ="${TENANT_TZ:-Asia/Almaty}"
HOUR="$(TZ="$TENANT_TZ" date +%H)"
if (( HOUR < 3 || HOUR >= 9 )); then
  echo "deploy window закрыт: сейчас ${HOUR}:00 ${TENANT_TZ} (разрешено 03:00–09:00)" >&2
  exit 1
fi

: "${DEPLOY_CMD:?DEPLOY_CMD is required}"
exec bash -c "$DEPLOY_CMD"
