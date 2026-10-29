# Деплой staging/prod

Одна команда — деплой, одна — откат. Окно: **03:00–09:00 по TZ тенанта**
(по умолчанию `Asia/Almaty`), не в часы работы заведения.

```bash
TENANT_TZ=Asia/Almaty \
DEPLOY_CMD='docker compose -f infra/docker-compose.prod.yml up -d --build' \
./infra/deploy/deploy.sh

ROLLBACK_CMD='docker compose -f infra/docker-compose.prod.yml up -d --no-build' \
./infra/deploy/rollback.sh
```

## Домены и TLS

`Caddyfile`:

- `*.menio.kz` — wildcard-домен платформы;
- кастомный домен тенанта — on-demand TLS с проверкой через
  `/internal/tls/ask` (тенант подтвердил DNS);
- секреты DNS/ACME — только из secret store.

## CI

`.github/workflows/deploy.yml` — ручной workflow (`workflow_dispatch`),
environment `staging`/`production`, запускает те же скрипты. Автодеплой с
main выключен: окно и подтверждение остаются за человеком.

Kubernetes не используется.
