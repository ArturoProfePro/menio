import { describe, expect, it } from "vitest";

import { createCartStore } from "./store";
import { CART_STORAGE_KEY, loadCart } from "./storage";
import { MemoryStorage } from "./testStorage";

const line = {
  itemId: "p-1",
  name: "Плов",
  currency: "KZT",
  quantity: 2,
  displayUnitPrice: "2900.00",
  modifierOptionIds: [],
};

describe("cart persistence", () => {
  it("переживает reload: новый store читает тот же storage", () => {
    const storage = new MemoryStorage();
    const firstStore = createCartStore(storage);
    firstStore.add(line);

    const reloadedStore = createCartStore(storage);
    const reloaded = reloadedStore.getSnapshot();

    expect(reloaded.lines).toHaveLength(1);
    expect(reloaded.lines[0]?.itemId).toBe("p-1");
    expect(reloaded.lines[0]?.quantity).toBe(2);
    expect(reloadedStore.count()).toBe(2);
  });

  it("битый JSON сбрасывается в пустую корзину", () => {
    const storage = new MemoryStorage();
    storage.setItem(CART_STORAGE_KEY, "{not-json");

    expect(loadCart(storage).lines).toEqual([]);
  });

  it("чужая версия и невалидная строка сбрасываются", () => {
    const storage = new MemoryStorage();
    storage.setItem(CART_STORAGE_KEY, JSON.stringify({ version: 2, lines: [] }));
    expect(loadCart(storage).lines).toEqual([]);

    storage.setItem(
      CART_STORAGE_KEY,
      JSON.stringify({ version: 1, lines: [{ itemId: "p-1", quantity: -1 }] }),
    );
    expect(loadCart(storage).lines).toEqual([]);
  });

  it("clear удаляет и состояние, и storage", () => {
    const storage = new MemoryStorage();
    const store = createCartStore(storage);
    store.add(line);
    store.clear();

    expect(store.getSnapshot().lines).toEqual([]);
    expect(storage.getItem(CART_STORAGE_KEY)).toBeNull();
  });
});
