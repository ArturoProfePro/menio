import type { OrderRow } from "../orders/orders";

const COOKING = new Set(["created", "accepted", "cooking", "pos_unavailable"]);
const READY = new Set(["ready"]);

export type ScreenOrders = {
  cooking: OrderRow[];
  ready: OrderRow[];
};

export function splitScreenOrders(rows: OrderRow[]): ScreenOrders {
  return {
    cooking: rows
      .filter((row) => COOKING.has(row.status))
      .sort((a, b) => a.createdAt.localeCompare(b.createdAt)),
    ready: rows
      .filter((row) => READY.has(row.status))
      .sort((a, b) => a.createdAt.localeCompare(b.createdAt)),
  };
}

export function orderNumber(id: string): string {
  return id.length > 6 ? id.slice(0, 6).toUpperCase() : id.toUpperCase();
}
