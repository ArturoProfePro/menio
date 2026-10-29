import { describe, expect, it } from "vitest";

import { exportCsvHref, filterOrders, validateOrderFilter, type OrderRow } from "./orders";

const rows: OrderRow[] = [
  {
    id: "o1",
    clientOrderId: "c1",
    status: "accepted",
    total: "100.00",
    currency: "KZT",
    tableLabel: "1",
    createdAt: "2026-10-05T12:00:00+00:00",
    itemsCount: 1,
  },
  {
    id: "o2",
    clientOrderId: "c2",
    status: "cancelled",
    total: "200.00",
    currency: "KZT",
    tableLabel: "2",
    createdAt: "2026-10-15T12:00:00+00:00",
    itemsCount: 2,
  },
  {
    id: "o3",
    clientOrderId: "c3",
    status: "accepted",
    total: "300.00",
    currency: "KZT",
    tableLabel: "1",
    createdAt: "2026-11-02T12:00:00+00:00",
    itemsCount: 1,
  },
];

const filter = { dateFrom: "2026-10-01", dateTo: "2026-10-31", status: "", table: "" };

describe("order history", () => {
  it("фильтрует по дате, статусу и столу", () => {
    expect(filterOrders(rows, filter).map((row) => row.id)).toEqual(["o1", "o2"]);
    expect(filterOrders(rows, { ...filter, status: "accepted" }).map((row) => row.id)).toEqual([
      "o1",
    ]);
    expect(filterOrders(rows, { ...filter, table: "2" }).map((row) => row.id)).toEqual(["o2"]);
  });

  it("валидирует даты", () => {
    expect(validateOrderFilter(filter)).toEqual([]);
    expect(validateOrderFilter({ ...filter, dateFrom: "2026-11-01" })).toHaveLength(1);
    expect(validateOrderFilter({ ...filter, dateFrom: "bad" })).toHaveLength(1);
  });

  it("строит ссылку CSV с фильтрами", () => {
    const href = exportCsvHref("/api/v1/orders/export.csv", {
      ...filter,
      status: "accepted",
      table: "1",
    });
    expect(href).toContain("date_from=2026-10-01");
    expect(href).toContain("status=accepted");
    expect(href).toContain("table_label=1");
  });
});
