# Нагрузочный тест

Цель: 200 одновременных гостей, 20 заказов/мин, p95 < 500 мс, 0 потерянных
заказов и 0 5xx. POS-вендор не тестируется — только наш API и mock-pos.

```bash
k6 run \
  -e BASE_URL=http://localhost:8000 \
  -e VENUE_ID=<venue-uuid> \
  loadtest/k6.js
```

Проверки:

- `http_req_duration p(95) < 500 ms`;
- `http_req_failed < 0.1%`;
- 200 VU на меню + 20 заказов/мин;
- каждый заказ получает `client_order_id`, статус читается.

Перед тестом: `make up`, `make migrate`, `make seed`; mock-pos должен быть
healthy. Результаты сохранять в PR, не в репозиторий.
