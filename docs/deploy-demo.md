# Демо-контур menio

Текущий демо-стенд: гость и кабинет на Vercel, backend и Redis на VPS, Postgres в Neon,
бэкапы в Cloudflare R2. Реальные POS и платежи не подключены: backend работает с
`mock-pos` в режиме `MENIO_ENV=staging`.

## Адреса

| Что | URL |
|---|---|
| Гость | https://menio-guest-beta.vercel.app/aurum |
| QR стола 7 | https://menio-guest-beta.vercel.app/v/aurum/7 |
| Кабинет | https://menio-admin.vercel.app/login |
| Backend health | http://91.208.206.210:8000/healthz |

Демо-вход: тенант `aurum`, `owner@aurum.test` / `demo`.

## Как устроено

- **Vercel → backend без своего домена.** Браузер ходит на `/api/backend/*`
  (same-origin), а route handler на Vercel проксирует запрос на
  `MENIO_API_URL=http://91.208.206.210:8000`.
- **Guest и Admin — отдельные Vercel-проекты.** У каждого свой proxy route и
  свой `NEXT_PUBLIC_MENIO_API_URL=/api/backend`.
- **Guest самодостаточен для Vercel.** Общие токены скопированы в
  `web/guest/packages/ui/tokens`, потому что Vercel собирает только
  `web/guest`, а не весь `web/`.
- **Backend** — `infra/docker-compose.demo.yml`: `api`, `redis`, `mock-pos`.
  Neon подключается по pooled asyncpg URL, Redis живёт на VPS.
- **Секреты** — только в `infra/.env.prod` на VPS (и локальной копии, которая
  не коммитится). В репозитории их нет.

## Переменные

Vercel (Production):

```text
MENIO_API_URL=http://91.208.206.210:8000
NEXT_PUBLIC_MENIO_API_URL=/api/backend
```

`infra/.env.prod` (имена, значения не коммитить):

```text
MENIO_DATABASE_URL=postgresql+asyncpg://...@...neon.tech/neondb?ssl=require
MENIO_SECRET_KEY=<fernet key>
MENIO_TENANT_TOKEN_SECRET=<random secret>
MENIO_S3_ENDPOINT=https://<account>.r2.cloudflarestorage.com
R2_ACCESS_KEY_ID=<r2 access key>
R2_SECRET_ACCESS_KEY=<r2 secret key>
R2_BUCKET=menio-backups
R2_MEDIA_BUCKET=menio-media
```

## Обновить backend

```bash
rsync -az -e "ssh -i ~/.ssh/menio_deploy -o IdentitiesOnly=yes" \
  --exclude '.git' --exclude '.venv' --exclude 'node_modules' \
  --exclude '.next' --exclude '.vercel' --exclude '.playwright-mcp' \
  --exclude 'infra/.env.prod' \
  ./ user1@91.208.206.210:~/menio/

scp -i ~/.ssh/menio_deploy infra/.env.prod \
  user1@91.208.206.210:~/menio/infra/.env.prod

ssh -i ~/.ssh/menio_deploy user1@91.208.206.210 \
  'cd ~/menio && docker compose -f infra/docker-compose.demo.yml up -d --build'
```

Миграции (когда появились новые):

```bash
ssh -i ~/.ssh/menio_deploy user1@91.208.206.210 \
  'cd ~/menio && docker compose -f infra/docker-compose.demo.yml --profile tools run --rm migrate'
```

## Бэкап

`backup` — отдельный контейнер: `pg_dump` идёт на direct endpoint Neon (не через
pooler), gzip уходит в `s3://menio-backups/<UTC timestamp>.dump.gz` (R2).

Ручной запуск:

```bash
ssh -i ~/.ssh/menio_deploy user1@91.208.206.210 \
  'cd ~/menio && docker compose -f infra/docker-compose.demo.yml --profile tools run --rm backup'
```

Cron на VPS (уже стоит): каждый день в 03:30 UTC.

```cron
30 3 * * * cd /home/user1/menio && /usr/bin/docker compose -f infra/docker-compose.demo.yml --profile tools run --rm backup >> /home/user1/menio-backup.log 2>&1
```

Lifecycle `menio-backups`: удалять объекты через 30 дней.

## Отношение к прод-стеку

Канонический прод-стек и доступ к серверу описаны в `docs/deploy.md`
(`infra/docker-compose.prod.yml`, Caddy, локальный Postgres). Этот файл — про
текущий демо-контур на Vercel + Neon; не смешивай их при деплое.

## Ограничения демо

- Backend слушает `:8000` напрямую; для пилота закрыть firewall-ом или
  поставить TLS reverse proxy.
- `MENIO_ENV=staging`, `MENIO_POS_PROVIDER=poster`, `MENIO_POS_BASE_URL` указывает
  на `mock-pos`. Для продакшена нужен реальный адаптер и ключи клиента.
- Платежи и фискализация не включены.
