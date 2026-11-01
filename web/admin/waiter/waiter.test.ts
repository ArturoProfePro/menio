import { describe, expect, it } from "vitest";

import {
  ageLabel,
  backAction,
  canCancel,
  filterForTab,
  nextAction,
  shortOrderId,
  statusLabel,
  tabForStatus,
} from "./waiter";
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

describe("waiter statuses", () => {
  it("раскладывает заказы по вкладкам", () => {
    expect(tabForStatus("created")).toBe("active");
    expect(tabForStatus("accepted")).toBe("active");
    expect(tabForStatus("pos_unavailable")).toBe("active");
    expect(tabForStatus("ready")).toBe("ready");
    expect(tabForStatus("completed")).toBe("done");
    expect(tabForStatus("cancelled")).toBe("done");
  });

  it("сортирует активные от старых к новым, а выдачу — наоборот", () => {
    const rows = [
      row("new", "accepted", "2026-11-01T12:00:00Z"),
      row("old", "accepted", "2026-11-01T10:00:00Z"),
      row("ready", "ready", "2026-11-01T11:00:00Z"),
    ];
    expect(filterForTab(rows, "active").map((x) => x.id)).toEqual(["old", "new"]);
    expect(filterForTab(rows, "ready").map((x) => x.id)).toEqual(["ready"]);
  });

  it("даёт следующее действие по статусу", () => {
    expect(nextAction("created")?.status).toBe("accepted");
    expect(nextAction("accepted")?.status).toBe("ready");
    expect(nextAction("ready")?.status).toBe("completed");
    expect(nextAction("completed")).toBeNull();
    expect(backAction("ready")?.status).toBe("accepted");
  });

  it("показывает понятные подписи", () => {
    expect(statusLabel("accepted")).toBe("Готовится");
    expect(statusLabel("ready")).toBe("Готов к выдаче");
    expect(statusLabel("completed")).toBe("Выдан");
  });
});

describe("waiter helpers", () => {
  it("сокращает номер и считает возраст", () => {
    expect(shortOrderId("88d96775-1d03")).toBe("88D967");
    expect(ageLabel("2026-11-01T10:00:00Z", Date.parse("2026-11-01T10:05:00Z"))).toBe("5 мин");
    expect(ageLabel("2026-11-01T10:00:00Z", Date.parse("2026-11-01T11:05:00Z"))).toBe(
      "1 ч 5 мин",
    );
  });

  it("разрешает отмену только для активных", () => {
    expect(canCancel("accepted")).toBe(true);
    expect(canCancel("ready")).toBe(false);
    expect(canCancel("completed")).toBe(false);
  });
});
