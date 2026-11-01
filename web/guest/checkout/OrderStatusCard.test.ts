import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";

import { OrderStatusCard } from "./OrderStatusCard";
import type { OrderView } from "./order";

const order: OrderView = {
  id: "order-42",
  client_order_id: "client-42",
  status: "accepted",
  total: "5800.00",
  currency: "KZT",
  pos_order_id: "pos-7",
  table_label: "7",
  customer_name: "Алия",
  created_at: "2026-10-29T10:00:00+00:00",
};

describe("OrderStatusCard", () => {
  it("показывает номер заказа, статус и сумму", () => {
    const html = renderToStaticMarkup(createElement(OrderStatusCard, { order }));

    expect(html).toContain("Заказ order-42");
    expect(html).toContain("Алия");
    expect(html).toContain("Заказ принят");
    expect(html).toContain("5800.00 KZT");
    expect(html).toContain("pos-7");
    expect(html).toContain('data-order-status="accepted"');
    expect(html).toContain('aria-live="polite"');
  });

  it("объясняет недоступность POS", () => {
    const html = renderToStaticMarkup(
      createElement(OrderStatusCard, { order: { ...order, status: "pos_unavailable" } }),
    );

    expect(html).toContain("Кухня временно недоступна");
  });
});
