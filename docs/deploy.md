# Прод: доступ и деплой

Единая точка правды: как попасть на сервер и что там делать. Если чего-то не
хватает — допиши сюда, а не спрашивай в чате заново.

## Доступ

| Что | Значение |
|---|---|
| Алиас SSH | `<ssh-alias>` (описан в `~/.ssh/config` на рабочей машине) |
| Пользователь | `deploy` (не `root`) |
| Ключ | `~/.ssh/<deploy-key>` (права `600`) |
| Пароль | не используется, только ключ |
| Домен | `menio.kz`, гости — `*.menio.kz`, кабинет — `app.menio.kz` |

Проверка, что доступ живой:

```bash
ssh <ssh-alias> 'hostname && uptime'
```

Если алиаса нет — его надо один раз создать локально (см. «Настройка машины»).

## Где что лежит на сервере

| Путь | Что |
|---|---|
| `/opt/menio` | репозиторий и `docker-compose.prod.yml` |
| `/etc/menio/menio.env` | секреты и настройки (не в git, права `600`) |
| `/var/backups/menio` | ночные дампы Postgres (bind-mount в контейнер `backup`) |
| `/var/log/menio` | логи приложения, если не смотрим через compose |

## Деплой

```bash
ssh <ssh-alias>
cd /opt/menio
git fetch --all && git checkout <тег-или-коммит>
docker compose --env-file /etc/menio/menio.env -f infra/docker-compose.prod.yml up -d --build
docker compose --env-file /etc/menio/menio.env -f infra/docker-compose.prod.yml ps
curl -fsS localhost:8000/healthz && curl -fsS localhost:8000/readyz
```

Откат — на предыдущий образ/тег, без пересборки:

```bash
docker compose --env-file /etc/menio/menio.env -f infra/docker-compose.prod.yml up -d --no-build
```

## Проверка после деплоя (обязательно)

1. `GET /healthz` → 200, `GET /readyz` → 200 (`db` и `redis` в `ok`).
2. Гостевое меню открывается, цены и фото на месте.
3. Логин в кабинет → 200.
4. В логах нет `500` за последние 5 минут.

Если хоть один пункт красный — откат, потом разбор.

## Жёсткие ограничения

- **Окно деплоя: 03:00–09:00 по `Asia/Almaty`.** В часы работы заведения —
  только по прямому указанию владельца.
- **Перед миграциями — бэкап.** `pg_dump` в `/var/backups/menio`, проверить размер.
- **Секреты не копируются в репозиторий и в чат.** Читаются на сервере из
  `/etc/menio/menio.env`.
- **Запрещено:** `docker compose down -v`, `DROP DATABASE/TABLE`, удаление
  бэкапов, ручная правка `.env` без записи в этом файле, работа от `root`.

## Настройка машины (один раз)

`~/.ssh/config`:

```sshconfig
Host <ssh-alias>
    HostName <IP-ИЛИ-ДОМЕН>
    User deploy
    IdentityFile ~/.ssh/<deploy-key>
    IdentitiesOnly yes
    ServerAliveInterval 30
```

Ключ: `ssh-keygen -t ed25519 -C "menio deploy" -f ~/.ssh/<deploy-key>`,
публичную часть добавить в `~deploy/.ssh/authorized_keys` на сервере.

## Что видит другой чат

Ничего передавать не нужно: агент читает этот файл и `~/.ssh/config`. Доступ
привязан к машине и пользователю, а не к чату — поэтому ключ должен быть
ограничен: отдельный пользователь `deploy`, отдельный ключ, только для этого
сервера.
