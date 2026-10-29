import { describe, expect, it } from "vitest";

import {
  CLIENT_ORDER_KEY,
  clearClientOrderId,
  getOrCreateClientOrderId,
} from "./idempotency";
import { MemoryStorage } from "./testStorage";

describe("client_order_id", () => {
  it("возвращает один и тот же id до очистки", () => {
    const storage = new MemoryStorage();

    const first = getOrCreateClientOrderId(storage);
    const second = getOrCreateClientOrderId(storage);

    expect(first).toBe(second);
    expect(first.length).toBeGreaterThan(0);
    expect(storage.getItem(CLIENT_ORDER_KEY)).toBe(first);
  });

  it("после очистки создаёт новый id", () => {
    const storage = new MemoryStorage();
    const first = getOrCreateClientOrderId(storage);

    clearClientOrderId(storage);
    const second = getOrCreateClientOrderId(storage);

    expect(second).not.toBe(first);
  });
});
