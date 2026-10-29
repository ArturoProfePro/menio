# Тенанты

Тенант — это **данные**, не форк приложения. В `tenants/<slug>/tenant.json`
лежат бренд, тема, меню, столы и владелец. Один и тот же `web/guest` и
`web/admin` обслуживают любого тенанта.

Демо: `tenants/aurum`.

```bash
make seed-aurum
# затем гостевой сайт: http://localhost:3001/aurum
# кабинет: http://localhost:3002/login, owner@aurum.test / demo
```
