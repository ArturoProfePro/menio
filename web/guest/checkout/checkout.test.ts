import { describe, expect, it, vi } from "vitest";

import { submitCheckout } from "./checkout";
import { CLIENT_ORDER_KEY } from "./idempotency";
import { buildOrderPayload, orderNumber, validateCustomerName, type CheckoutInput, type CreateOrderPayload, type OrderApi, type OrderView } from "./order";
import { MemoryStorage } from "./testStorage";

const input: CheckoutInput = {
  venueId: "venue-1",
  tableLabel: "7",
  lines: [{ posId: "p-1", quantity: 2, modifierOptionIds: ["m-1"] }],
};

function order(status: string): OrderView {
  return {
    id: "order-1",
    client_order_id: "client-1",
    status,
    total: "5800.00",
    currency: "KZT",
    pos_order_id: status === "accepted" ? "pos-1" : null,
    table_label: "7",
    created_at: "2026-10-29T10:00:00+00:00",
  };
}

function apiReturning(status: string): OrderApi {
  return {
    createOrder: vi.fn(async (payload: CreateOrderPayload) => ({
      ...order(status),
      client_order_id: payload.client_order_id,
    })),
    getOrder: vi.fn(async () => order(status)),
  };
}

describe("buildOrderPayload", () => {
  it("передаёт имя гостя и обрезает пробелы", () => {
    const payload = buildOrderPayload({ ...input, customerName: "  Алия  " }, "client-1");

    expect(payload.customer_name).toBe("Алия");
  });

  it("без имени не добавляет поле", () => {
    const payload = buildOrderPayload({ ...input, customerName: "   " }, "client-1");

    expect(payload.customer_name).toBeUndefined();
  });

  it("отклоняет имя из одного символа", () => {
    expect(() => buildOrderPayload({ ...input, customerName: "А" }, "c")).toThrow(/имя/);
  });

  it("не отправляет цену клиента, только позиции и модификаторы", () => {
    const payload = buildOrderPayload(input, "client-1");

    expect(payload.client_order_id).toBe("client-1");
    expect(payload.venue_id).toBe("venue-1");
    expect(payload.table_label).toBe("7");
    expect(payload.cart.lines).toEqual([
      { pos_id: "p-1", quantity: 2, modifier_option_ids: ["m-1"] },
    ]);
    expect("price" in payload.cart.lines[0]!).toBe(false);
  });

  it("отклоняет пустую корзину и плохое количество", () => {
    expect(() => buildOrderPayload({ ...input, lines: [] }, "c")).toThrow(/пуста/);
    expect(() =>
      buildOrderPayload({ ...input, lines: [{ posId: "p-1", quantity: 0 }] }, "c"),
    ).toThrow(/количество/);
  });
});

describe("validateCustomerName", () => {
  it("требует имя для кухни и ТВ-экрана", () => {
    expect(validateCustomerName("")).toMatch(/имя/);
    expect(validateCustomerName(" А ")).toMatch(/имя/);
    expect(validateCustomerName("Алия")).toBeNull();
  });
});

describe("orderNumber", () => {
  it("сокращает UUID, но не трогает короткий id", () => {
    expect(orderNumber("88d96775-1d03-4ac4-91a5-cdf1f59583af")).toBe("88D967");
    expect(orderNumber("order-42")).toBe("order-42");
  });
});

describe("submitCheckout", () => {
  it("двойной тап до ответа использует один client_order_id", async () => {
    const storage = new MemoryStorage();
    const api = apiReturning("created");

    await Promise.all([
      submitCheckout(api, storage, input),
      submitCheckout(api, storage, input),
    ]);

    const calls = (api.createOrder as ReturnType<typeof vi.fn>).mock.calls;
    const ids = calls.map(([payload]) => (payload as CreateOrderPayload).client_order_id);
    expect(new Set(ids).size).toBe(1);
    expect(storage.getItem(CLIENT_ORDER_KEY)).toBe(ids[0]);
  });

  it("pos_unavailable сохраняет ключ для повтора", async () => {
    const storage = new MemoryStorage();
    await submitCheckout(apiReturning("pos_unavailable"), storage, input);

    expect(storage.getItem(CLIENT_ORDER_KEY)).not.toBeNull();
  });

  it("подтверждённый заказ очищает ключ", async () => {
    const storage = new MemoryStorage();
    await submitCheckout(apiReturning("accepted"), storage, input);

    expect(storage.getItem(CLIENT_ORDER_KEY)).toBeNull();
  });
});
