import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";

import { MenuCatalog } from "./MenuCatalog";
import type { MenuCatalog as MenuCatalogData } from "./schema";

const menu: MenuCatalogData = {
  categories: [
    {
      id: "cat-1",
      name: "Салаты",
      items: [
        {
          id: "p-1",
          name: "Цезарь",
          price: "2900.00",
          currency: "KZT",
          isStopList: false,
          modifierGroups: [],
        },
      ],
    },
    {
      id: "cat-2",
      name: "Горячее",
      items: [
        {
          id: "p-2",
          name: "Плов",
          price: "3400.00",
          currency: "KZT",
          isStopList: true,
          modifierGroups: [],
        },
      ],
    },
  ],
};

describe("MenuCatalog", () => {
  it("рендерит категории и позиции по порядку", () => {
    const html = renderToStaticMarkup(createElement(MenuCatalog, { menu }));

    expect(html).toContain('data-block="menu-catalog"');
    expect(html.indexOf("Салаты")).toBeLessThan(html.indexOf("Горячее"));
    expect(html.indexOf("Цезарь")).toBeLessThan(html.indexOf("Плов"));
    expect(html).toContain('aria-labelledby="category-cat-1"');
  });

  it("показывает пустое состояние", () => {
    const html = renderToStaticMarkup(createElement(MenuCatalog, { menu: { categories: [] } }));
    expect(html).toContain("Меню пока пустое");
  });
});
