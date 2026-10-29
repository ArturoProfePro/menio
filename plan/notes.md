# Заметки агента по решениям

Здесь фиксируются решения, которые не входят в `plan/02-architecture.md`, но
влияют на архитектуру или эксплуатацию. `plan/02-architecture.md` не менялся.

## A-06 — поиск тенанта до RLS (нужно решение владельца)

Логин идёт по `tenant_slug`, а до аутентификации `app.tenant_id` ещё нет.
`tenant` под FORCE RLS, поэтому `find_tenant_id_by_slug` ходит отдельным
соединением и в локальном стенде использует суперпользователя `menio`.

**В проде это не сработает с ролью `menio_app`.** Нужно выбрать один вариант:

1. отдельный control-plane DSN с ограниченной ролью только на `tenant`;
2. `SECURITY DEFINER` функция `auth_find_tenant(slug)` с фиксированным поиском;
3. кэш `host/slug -> tenant_id` в control plane (Redis/таблица), обновляемый
   при провижининге.

До решения A-06 считается локально-зелёным, но не готовым к боевому логину.

## A-08/A-10 — столы заведения

A-08 требует 20 столов, а в исходной схеме (`A-03`) сущности стола не было.
Добавлена задача **A-10** и таблица `dining_table`:
`tenant_id`, `venue_id`, `label`, `seats`, `is_active`, FORCE RLS,
UNIQUE `(tenant_id, venue_id, label)`. QR-токен — отдельно в C-08.

A-08 теперь зависит от A-10. Это не расширение scope A-08, а отдельная задача.

## A-09 — аудит на уровне приложения + append-only в БД

Доменных сервисов меню/заказов/тем ещё нет, поэтому триггеры на каждую таблицу
сейчас дали бы больше шума, чем пользы. Сделано:

- `app/core/audit/record` и `audited_change` — запись в той же транзакции;
- сервисы обязаны оборачивать изменения меню/заказа/темы в `audited_change`;
- `audit_log` append-only триггером, даже для владельца таблицы.

Когда появятся сервисы B-05/C-06/D-08, проверить, что каждый путь изменения
действительно вызывает аудит. Если нет — добавить DB-триггеры точечно.

## A-06 — зависимость argon2-cffi

Приёмка требует «пароли только argon2id». В проекте не было библиотеки Argon2,
а `backend/pyproject.toml` и `uv.lock` не входили в scope A-06.

Добавлен `argon2-cffi 25.1.0` (MIT). Альтернативы `hashlib.scrypt`/`bcrypt`
не выполняют приёмку. Это единственное расширение scope A-06, обосновано в
коммите. Хеши `$argon2i$` и `$argon2d$` отклоняются.

## B-02 — mock-pos и образ MinIO

`mock-pos` — stdlib-сервер на `python:3.12-alpine`, поднимается в compose на
`:8081`, сценарии: `500`, `timeout`, `empty`, `stop_list`, `duplicate`.

Отдельная проблема окружения: Docker Hub не отдаёт `minio/minio:latest`
(`pull access denied`). Чтобы `make up` прошёл локально, образ
`elestio/minio:latest` был вручную помечен как `minio/minio:latest`. В
`infra/docker-compose.yml` ссылка пока осталась прежней.

**Нужно решение по infra:** перейти на поддерживаемый registry/образ MinIO или
зафиксировать конкретный digest. Иначе на чистой машине/CI `make up` упадёт.

## B-04 — граница pos_unavailable

Адаптер Poster бросает `PosUnavailable` (5xx/таймаут/транспорт) и
`PosterRejected` (4xx). Он **не** хранит заказы и не меняет их статус: это
обязанность ordering-сервиса (появится в C-06). Unit-тест фиксирует контракт
на тестовом двойнике: заказ сохраняется до вызова POS и при ошибке получает
`pos_unavailable`.

Пока ordering нет, durable-очереди повтора тоже нет. До C-06 acceptance B-04
проверяется на уровне адаптера, а не сквозного заказа.

## C-05 — модификаторы в корзине

Серверная валидация корзины считает только базовую цену `menu_item` из БД.
Модификаторы в C-04 живут на клиенте, а в схеме БД таблиц модификаторов нет.
`modifier_option_ids` принимаются, но в цене не участвуют — иначе сервер
подтвердил бы цену, которую не может проверить.

До C-06 нужно решить: таблицы `menu_modifier_group`/`menu_modifier_option`
или JSONB на `menu_item`. Без этого заказ с модификатором будет недосчитан.

## C-06 — заказ, POS и очередь повтора

`OrderService.create`: валидация корзины и вставка `orders/order_item` — одна
транзакция, коммит, затем вызов POS. Успех → `accepted` + `pos_order_id`,
`PosUnavailable` → `pos_unavailable` + id в `PosRetryQueue`. Дубликат
`client_order_id` возвращает существующий заказ и не вызывает POS повторно.
`drain()` обрабатывает очередь; при неудаче возвращает заказ в очередь.

**Не подключено в `main.py`** (вне scope C-06): `orders_router`, `app.state.pos`,
`app.state.pos_retry_queue`. Для реального HTTP-чекаута интегратору нужно:
1. включить `orders_router` в `create_app`;
2. положить POS-адаптер в `app.state.pos` (сейчас `None` → заказ сразу
   `pos_unavailable` и в очередь);
3. запускать `drain()` воркером (D-03/F-02);
4. выдать гостю tenant-токен: `orders_router` использует `require_tenant_context`,
   а эндпоинта выдачи гостевого токена пока нет.

Модификаторы по-прежнему не входят в цену заказа (см. раздел C-05).

## D-02 — онбординг POS и секрет

Для шифрования credentials добавлена `cryptography` (Fernet). Нужен
`MENIO_SECRET_KEY` — urlsafe base64 32 байта; без него онбординг падает
`OnboardingNotConfigured`, а не хранит ключ открытым. В `.env.example` переменная
пока не добавлена (вне scope D-02).

`OnboardingService` и `OnboardingWizard` не подключены к HTTP/маршруту кабинета:
сервис тестируется напрямую, визард принимает `OnboardingApi`. Для реального
онбординга нужен роут + клиент к backend; это следующая интеграционная работа.

## D-03 — SSE и кухня

Шина событий в `app/ordering/events.py` — in-process (asyncio queues). Для
нескольких API-процессов нужен Redis pub/sub; сейчас события не переживут
рестарт процесса. Буфер на 100 событий и `Last-Event-ID` дают восстановление
после разрыва SSE.

`events_api` и `KitchenBoard` не подключены к `main.py`/маршруту админки —
это интеграционная работа вместе с выдачей staff-токена. Accept/reject идут
через `OrderService.set_status` и публикуют `order.status`.

## F-07 — visual и канарейка

10 эталонных скриншотов лежат в `web/e2e/visual/visual.spec.ts-snapshots/`
(Linux, Playwright 1.64). CI `visual.yml` использует тот же Chromium/OS.
`isCanary(tenantId)` — чистая функция 5% по hash(id); маршрутизация канарейки
(24 ч, затем все) ещё не подключена к выдаче темы.

## После 49/49 — интеграционные границы

Задачи закрыты на уровне сервисов/компонентов/контрактов, но часть роутеров
ещё не включена в `backend/app/main.py` и `web/admin`:

- `auth_router`, `venues_router`, `orders_router`, `events_api`;
- `OnboardingService` + `OnboardingWizard`, `KitchenBoard`, `MenuAdminTable`,
  `OrderHistoryTable`, `AnalyticsCards`, `ThemeEditor` — компоненты/сервисы
  без страниц-маршрутов;
- POS-адаптер в `app.state.pos` не выставляется автоматически;
- гостевой tenant-токен не выдаётся;
- in-process SSE/очереди (webhooks, fiscal, POS retry) требуют Redis/воркера
  для нескольких процессов;
- модификаторы не входят в цену заказа (нет схемы модификаторов).

Это следующая интеграционная работа, не «недоделанные acceptance»: каждый
пункт имеет тесты на своём слое.

## Scope-корректировки

- **A-09**: в scope добавлен `backend/tests/test_audit*` — без тестов задача не
  проходит Definition of Done.
- **A-10** добавлена как отдельная задача, A-08 зависит от неё.
- `plan/board.html` перегенерирован после каждого статуса.

## INT-01 — рабочая интеграция guest/admin

Сделано:
- `main.py` подключает auth/venues/orders/kitchen/public/admin, CORS, PosterAdapter к mock-pos, Redis-очередь.
- Публичный API: tenant/theme, menu, create order, order status — гость ходит без staff-токена.
- Guest: tenant/menu/theme из БД, интерактивная корзина, checkout, polling статуса.
- Admin: реальный login в backend, точки, меню, история/CSV, аналитика, онбординг, тема.
- `tenants/aurum/tenant.json` + `make seed-aurum`: data-driven тенант без форка.
- Проверено вживую: `/aurum` → добавить блюдо → checkout → `accepted` + `poster-N`;
  admin login owner@aurum.test/demo → меню/история/аналитика.

Ограничения:
- `eventSource` не умеет Authorization header; отдельная страница кухни не подключена
  (SSE-роутер и `KitchenBoard` есть, нужен auth-proxy/query-token).
- Публичный tenant lookup использует app-engine (control-plane тема из A-06).
- Cookie `menio_admin` — маркер; access-token в localStorage, не httpOnly (следующий шаг).
- Онбординг POS требует `MENIO_SECRET_KEY`; локально он в `backend/.env` (не коммитится).
- Реальные POS/платежи не используются; mock-pos + sandbox-адаптеры.
