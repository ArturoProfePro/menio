# menio

SaaS для ресторанов: гость сканирует QR, видит живое меню из POS, заказывает,
платит и получает фискальный чек. Заказ уходит на кухню в POS.

Документы: `plan/01-mvp-build-plan.md` (план), `plan/02-architecture.md` (архитектура),
`plan/backlog.yaml` (источник правды по задачам), `docs/onboarding.md` (подключение точки).

## Что внутри

- мультитенантность на уровне Postgres: `FORCE ROW LEVEL SECURITY`, контекст
  тенанта через `SET LOCAL`, отдельная роль приложения;
- гостевое меню, заказ, оплата и фискальный чек как append-only журнал;
- контрактные тесты POS-адаптеров (Poster, iiko, reference) и mock-pos для
  сценариев сбоев;
- кабинет и гостевое приложение на Next.js 16, общие UI-токены;
- CI: ruff, mypy, pytest на реальном Postgres, eslint, tsc, vitest.

Хостинговый демо-стенд выключен. Локальный контур поднимается командами ниже и
работает целиком: гость, кабинет, backend, mock-pos.

## Быстрый старт

Нужно: Docker + Compose, Node.js ≥ 20.9, [uv](https://docs.astral.sh/uv/) (Python 3.12
поставит сам). Все команды — из корня репозитория.

```bash
make env          # .env из .env.example (только dev-секреты)
make up           # postgres, redis, minio
make migrate      # схема + RLS
make seed-aurum   # демо-тенант Aurum: 5 категорий, 12 блюд, 20 столов, тема
```

Дальше — три процесса в отдельных терминалах:

```bash
make dev          # backend   → http://localhost:8000/docs
make dev-guest    # гость     → http://localhost:3001/aurum
make dev-admin    # кабинет   → http://localhost:3002/login
```

Демо-вход в кабинет: тенант `aurum`, `owner@aurum.test` / `demo`.

Открывать строго через `localhost`, не `127.0.0.1`: Next 16 блокирует dev-ресурсы
с чужого origin, страница не гидрируется и форма уходит нативным GET.

## Проверки

```bash
make check   # ruff, mypy, pytest, eslint, tsc, vitest
make test    # то же
make board   # перегенерировать plan/board.html из backlog.yaml
python3 scripts/next_task.py   # следующая разблокированная задача
```

Сквозной прогон без реальных POS и денег:

```bash
PYTHONPATH=backend:. uv run --project backend python e2e/full_path.py
```

## Структура

```
backend/   FastAPI, SQLAlchemy 2, Alembic, RLS (app/core/tenancy, app/db, app/payments)
web/guest  гостевое приложение (Next.js, App Router)
web/admin  кабинет
web/packages/ui  блоки и токены темы
mocks/     mock-pos: Poster, iiko, сценарии сбоев
infra/     docker-compose, бэкапы, деплой
```
