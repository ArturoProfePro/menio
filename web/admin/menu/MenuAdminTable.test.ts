import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it, vi } from "vitest";

import { MenuAdminTable } from "./MenuAdminTable";
import type { AdminMenuItem, MenuAdminApi } from "./menuAdmin";

const api: MenuAdminApi = {
  listItems: vi.fn(async () => []),
  updateItem: vi.fn(async () => ({
    id: "1",
    posId: "p-1",
    name: "Плов",
    price: "3100.00",
    currency: "KZT",
    isStopList: true,
    isActive: true,
  })),
};

const items: AdminMenuItem[] = [
  {
    id: "1",
    posId: "p-1",
    name: "Плов",
    price: "2900.00",
    currency: "KZT",
    isStopList: false,
    isActive: true,
  },
  {
    id: "2",
    posId: "p-2",
    name: "Стоп",
    price: "1000.00",
    currency: "KZT",
    isStopList: true,
    isActive: true,
  },
];

describe("MenuAdminTable", () => {
  it("показывает цену, стоп-лист и скрытие", () => {
    const html = renderToStaticMarkup(
      createElement(MenuAdminTable, { api, initialItems: items }),
    );

    expect(html).toContain("Плов");
    expect(html).toContain("Сохранить цену");
    expect(html).toContain("В стоп-лист");
    expect(html).toContain("Убрать из стоп-листа");
    expect(html).toContain("Скрыть");
    expect(html).toContain('data-stop-list="true"');
  });
});
