import { describe, expect, it } from "vitest";

import {
  applyKitchenEvent,
  initialKitchenState,
  kitchenOrders,
  parseKitchenEvent,
  setConnection,
  type KitchenEvent,
} from "./events";

function event(seq: number, status: string): KitchenEvent {
  return {
    seq,
    type: seq === 1 ? "order.created" : "order.status",
    order_id: "order-1",
    status,
    payload: { client_order_id: "client-1" },
  };
}

describe("kitchen events", () => {
  it("парсит SSE payload и отбрасывает мусор", () => {
    expect(parseKitchenEvent(JSON.stringify(event(1, "created")))?.order_id).toBe("order-1");
    expect(parseKitchenEvent("{bad")).toBeNull();
    expect(parseKitchenEvent(JSON.stringify({ seq: 1 }))).toBeNull();
  });

  it("создаёт заказ и обновляет статус", () => {
    const created = applyKitchenEvent(initialKitchenState, event(1, "created"));
    const accepted = applyKitchenEvent(created, event(2, "accepted"));

    expect(created.orders["order-1"]?.status).toBe("created");
    expect(accepted.orders["order-1"]?.status).toBe("accepted");
    expect(accepted.orders["order-1"]?.clientOrderId).toBe("client-1");
    expect(accepted.lastEventId).toBe(2);
  });

  it("replay не дублирует и не откатывает состояние", () => {
    const state = applyKitchenEvent(initialKitchenState, event(2, "accepted"));
    const replayed = applyKitchenEvent(state, event(1, "created"));

    expect(replayed).toBe(state);
  });

  it("убранные заказы не висят на доске, переподключение видно", () => {
    const state = applyKitchenEvent(initialKitchenState, event(1, "cancelled"));
    expect(kitchenOrders(state)).toEqual([]);

    const reconnecting = setConnection(state, "reconnecting");
    expect(reconnecting.connection).toBe("reconnecting");
  });
});
