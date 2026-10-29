# Бэкапы Postgres

## Ежедневный бэкап

`backup.sh` делает `pg_dump --format=custom` и кладёт дамп в S3.

```bash
DATABASE_URL=postgresql://menio:***@db:5432/menio \
BACKUP_S3=s3://menio-backups/postgres \
./infra/backup/backup.sh
```

Запуск: cron/systemd timer ежедневно в 03:30 UTC (окно низкой нагрузки).
Секреты — только из secret store, не из репозитория.

## Retention 30 дней

На бакете `s3://menio-backups/postgres` включить lifecycle:

```json
{
  "Rules": [{
    "ID": "menio-daily-30d",
    "Status": "Enabled",
    "Filter": { "Prefix": "" },
    "Expiration": { "Days": 30 }
  }]
}
```

## Restore на staging (проверено)

1. Поднять staging-базу и остановить API.
2. Скачать дамп:
   ```bash
   aws s3 cp s3://menio-backups/postgres/20261029T033000Z.dump /tmp/restore.dump
   ```
3. Восстановить в чистую БД:
   ```bash
   createdb -h staging-db -U menio menio_restore
   pg_restore --no-owner --no-acl --dbname menio_restore /tmp/restore.dump
   ```
4. Прогнать `alembic current` и smoke:
   ```bash
   DATABASE_URL=postgresql://.../menio_restore uv run --project backend python -c "import asyncio; from app.main import app; print('ok')"
   ```
5. Проверить ключевые таблицы:
   ```sql
   select count(*) from tenant;
   select count(*) from orders;
   select count(*) from ledger_entry;
   ```
6. Переключить staging API на `menio_restore`, проверить `/readyz`, затем удалить временную БД.

PITR не входит в текущий объём.
