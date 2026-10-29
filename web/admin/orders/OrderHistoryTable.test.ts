import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";

import { OrderHistoryTable } from "./OrderHistoryTable";

const row = {
  id: "o1",
  clientOrderId: "c1",
  status: "accepted",
  total: "100.00",
  currency: "KZT",
  tableLabel: "1",
  createdAt: "2026-10-05T12:00:00+00:00",
  itemsCount: 1,
};

describe("OrderHistoryTable", () => {
  it("показывает фильтры, заказ и ссылку CSV", () => {
    const html = renderToStaticMarkup(
      createElement(OrderHistoryTable, { rows: [row] }),
    );

    expect(html).toContain("История заказов");
    expect(html).toContain("Статус");
    expect(html).toContain("Стол");
    expect(html).toContain("Скачать CSV за период");
    expect(html).toContain("100.00 KZT");
  });
});
