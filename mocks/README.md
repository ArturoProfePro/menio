# mock-pos

Один stdlib-сервер для двух провайдеров. Без реальных API, ключей и денег.

## Запуск

```bash
make up                         # mock-pos поднимется в docker-compose на :8081
python3 mocks/selftest.py       # все сценарии без Docker
python3 mocks/server.py --port 8080
```

## Эндпоинты

| Провайдер | Метод | Путь |
|---|---|---|
| Poster | GET | `/poster/api/v1/menu` |
| Poster | POST | `/poster/api/v1/orders` |
| Poster | GET | `/poster/api/v1/orders/{pos_order_id}` |
| Poster | GET | `/poster/api/v1/stop-list` |
| iiko | POST | `/iiko/api/1/auth` |
| iiko | GET | `/iiko/api/1/nomenclature` |
| iiko | POST | `/iiko/api/1/order/create` |
| iiko | GET | `/iiko/api/1/order/status/{pos_order_id}` |
| iiko | GET | `/iiko/api/1/stop-lists` |
| admin | GET | `/healthz` |
| admin | GET | `/mock/state` |
| admin | POST | `/mock/reset` |
| admin | POST | `/mock/scenario` |

## Сценарии сбоев

| Сценарий | Поведение |
|---|---|
| `500` | ответ 500 до обработчика |
| `timeout` | пауза `--timeout-seconds` (по умолчанию 10 с) |
| `empty` | пустое меню (`items` / `products` пустые) |
| `stop_list` | позиция из стоп-листа помечена `is_stop_list: true` |
| `duplicate` | заказ получает `duplicate: true` и фиксированный id |

Сценарий передаётся как `?scenario=...`, заголовком `X-Mock-Scenario` или
глобально:

```bash
curl -X POST localhost:8081/mock/scenario -d '{"scenario":"500"}'
curl -X POST localhost:8081/mock/reset
```

Дубль заказа по `client_order_id` работает всегда: второй POST возвращает тот же
`pos_order_id` с `duplicate: true`, счётчик заказов не растёт.
