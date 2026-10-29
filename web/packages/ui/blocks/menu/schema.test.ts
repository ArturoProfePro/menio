import { describe, expect, it } from "vitest";

import { parseMenuCatalog } from "./schema";

const validMenu = {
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
          modifierGroups: [
            {
              id: "extras",
              name: "Добавки",
              multiple: true,
              options: [{ id: "cheese", name: "Сыр", price: "200.50" }],
            },
          ],
        },
      ],
    },
  ],
};

describe("parseMenuCatalog", () => {
  it("применяет дефолты", () => {
    const menu = parseMenuCatalog(validMenu);
    const item = menu.categories[0]?.items[0];

    expect(item?.isStopList).toBe(false);
    expect(item?.modifierGroups[0]?.required).toBe(false);
    expect(item?.modifierGroups[0]?.multiple).toBe(true);
  });

  it("неизвестное поле — ошибка", () => {
    expect(() =>
      parseMenuCatalog({
        categories: [{ id: "c", name: "C", items: [{ ...validMenu.categories[0]!.items[0], evil: 1 }] }],
      }),
    ).toThrow(/Некорректное меню/);
  });

  it("неверная валюта — ошибка", () => {
    expect(() =>
      parseMenuCatalog({
        categories: [
          {
            id: "c",
            name: "C",
            items: [{ id: "p", name: "P", price: "1.00", currency: "kzt" }],
          },
        ],
      }),
    ).toThrow(/Некорректное меню/);
  });
});
