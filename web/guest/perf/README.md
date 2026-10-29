# Performance budget

Проверка гостевого приложения в CI: `.github/workflows/perf.yml`.

| Бюджет | Значение |
|---|---|
| LCP на throttled 3G Fast | < 2 000 мс |
| JS первого экрана | < 300 КБ (307 200 байт) |
| Lighthouse mobile performance | ≥ 90 |

Локально:

```bash
cd web
npx next build guest
npx next start guest -p 3000 &
npx --yes @lhci/cli@0.15.1 autorun --config=guest/lighthouserc.json
```

Троттлинг задан в `lighthouserc.json`: RTT 150 мс, 1638.4 кбит/с,
CPU slowdown ×4. Это ближе к «3G Fast», чем дефолтный Slow 4G Lighthouse.
