import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";

import { MenuItemCard } from "./MenuItemCard";
import type { MenuItem } from "./schema";

const item: MenuItem = {
  id: "p-1",
  name: "Плов",
  description: "Баранина, рис, зира",
  price: "2900.00",
  currency: "KZT",
  isStopList: false,
  modifierGroups: [
    {
      id: "extras",
      name: "Добавки",
      required: false,
      multiple: true,
      options: [
        { id: "cheese", name: "Сыр", price: "200.50", default: true },
        { id: "egg", name: "Яйцо", price: "100" },
      ],
    },
  ],
};

describe("MenuItemCard", () => {
  it("считает цену с модификатором по умолчанию и доступен с клавиатуры", () => {
    const html = renderToStaticMarkup(createElement(MenuItemCard, { item }));

    expect(html).toContain("3100.50 KZT");
    expect(html).toContain("<fieldset");
    expect(html).toContain("<legend");
    expect(html).toContain('type="checkbox"');
    expect(html).toContain('aria-live="polite"');
    expect(html).toContain('aria-label="Уменьшить количество"');
    expect(html).toContain('aria-label="Увеличить количество"');
    expect(html).toContain('aria-labelledby');
    expect(html).toContain("Баранина, рис, зира");
  });

  it("стоп-лист визуально отличим и не содержит кликабельных контролов", () => {
    const html = renderToStaticMarkup(
      createElement(MenuItemCard, { item: { ...item, isStopList: true } }),
    );

    expect(html).toContain('data-stop-list="true"');
    expect(html).toContain('aria-disabled="true"');
    expect(html).toContain("Стоп-лист");
    expect(html).toContain("stopList");
    expect(html).not.toContain("<button");
    expect(html).not.toContain("<input");
  });
});
