# Visual regression

10 референсных тем × блоки меню/контактов. Скриншоты сравниваются в CI;
изменение библиотеки или токенов ловится до прода.

```bash
cd web
npx playwright test --config=e2e/visual/playwright.config.ts
# обновить эталоны после осознанного изменения дизайна:
npx playwright test --config=e2e/visual/playwright.config.ts --update-snapshots
```

Канарейка: `isCanary(tenantId)` — 5% тенантов по детерминированному hash(id),
раскатка на 24 часа, затем все. Функция не зависит от БД и покрыта тестом.

Workflow: `.github/workflows/visual.yml`.
