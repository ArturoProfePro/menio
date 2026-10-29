#!/usr/bin/env bash
# Откат одной командой. Тот же контракт, что у deploy.sh.
set -euo pipefail

: "${ROLLBACK_CMD:?ROLLBACK_CMD is required}"
exec bash -c "$ROLLBACK_CMD"
