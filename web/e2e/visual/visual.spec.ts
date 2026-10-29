import { expect, test } from "@playwright/test";

import { THEME_PRESETS, themeToCss } from "../../packages/ui/tokens";

const BLOCK_MARKUP = `
  <main>
    <header><h1>Меню заведения</h1><p>Живое меню и заказ по QR</p></header>
    <section data-block="dish-grid">
      <h2>Хиты</h2>
      <ul>
        <li><h3>Плов</h3><p>Баранина, рис, зира</p><p>3400.00 KZT</p></li>
        <li><h3>Цезарь</h3><p>Романо, курица, пармезан</p><p>2900.00 KZT</p></li>
      </ul>
    </section>
    <section data-block="contacts"><h2>Контакты</h2><address>Алматы, пр. Абая, 1</address></section>
  </main>
`;

const BASE_CSS = `
  body { background: var(--color-bg); color: var(--color-text); font-family: var(--font-body), sans-serif; margin: 0; }
  main { max-width: 720px; margin: 0 auto; padding: 24px; }
  h1, h2, h3 { font-family: var(--font-display), serif; }
  ul { list-style: none; padding: 0; display: grid; gap: 12px; }
  li { background: var(--color-surface); border-left: 3px solid var(--color-accent); border-radius: var(--radius-card); padding: 16px; }
`;

for (const theme of Object.values(THEME_PRESETS)) {
  test(`theme ${theme.name}`, async ({ page }) => {
    await page.setContent(`
      <!doctype html>
      <html lang="ru" data-theme="${theme.name}" data-density="${theme.tokens.density}">
        <head><style>${themeToCss(theme)}${BASE_CSS}</style></head>
        <body>${BLOCK_MARKUP}</body>
      </html>
    `);

    await expect(page).toHaveScreenshot(`${theme.name}.png`);
  });
}
