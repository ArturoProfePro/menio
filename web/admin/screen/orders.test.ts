import { describe, expect, it } from "vitest";

import { orderNumber, splitScreenOrders } from "./orders";
import type { OrderRow } from "../orders/orders";

const row = (id: string, status: string, createdAt = "2026-11-01T10:00:00Z"): OrderRow => ({
  id,
  clientOrderId: `c-${id}`,
  status,
  total: "1000.00",
  currency: "KZT",
  tableLabel: "1",
  customerName: "Алия",
  createdAt,
  itemsCount: 1,
});

describe("splitScreenOrders", () => {
  it("делит заказы на готовящиеся и готовые", () => {
    const result = splitScreenOrders([
      row("a", "accepted"),
      row("b", "ready"),
      row("c", "created"),
      row("d", "completed"),
      row("e", "cancelled"),
    ]);

    expect(result.cooking.map((x) => x.id)).toEqual(["a", "c"]);
    expect(result.ready.map((x) => x.id)).toEqual(["b"]);
  });

  it("не показывает выданные и отменённые заказы", () => {
    const result = splitScreenOrders([row("d", "completed"), row("e", "cancelled")]);
    expect(result.cooking).toHaveLength(0);
    expect(result.ready).toHaveLength(0);
  });

  it("сортирует готовящиеся по времени", () => {
    const result = splitScreenOrders([
      row("late", "accepted", "2026-11-01T12:00:00Z"),
      row("early", "accepted", "2026-11-01T10:00:00Z"),
    ]);
    expect(result.cooking.map((x) => x.id)).toEqual(["early", "late"]);
  });
});

describe("orderNumber", () => {
  it("делает короткий номер для экрана", () => {
    expect(orderNumber("88d96775-1d03-4ac4-91a5-cdf1f59583af")).toBe("88D967");
    expect(orderNumber("abc")).toBe("ABC");
  });
});
