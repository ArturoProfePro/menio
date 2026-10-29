import { describe, expect, it } from "vitest";

import {
  addLine,
  clampQuantity,
  itemCount,
  removeLine,
  setQuantity,
  subtotalMinor,
} from "./cart";
import { EMPTY_CART, type CartLine, type CartState } from "./storage";

const line = {
  itemId: "p-1",
  name: "Плов",
  currency: "KZT",
  quantity: 2,
  displayUnitPrice: "2900.00",
  modifierOptionIds: [],
};

function first(cart: CartState): CartLine {
  const [head] = cart.lines;
  if (!head) throw new Error("корзина пуста");
  return head;
}

describe("cart reducer", () => {
  it("добавляет и объединяет одинаковые позиции", () => {
    const once = addLine(EMPTY_CART, line);
    const twice = addLine(once, line);

    expect(EMPTY_CART.lines).toHaveLength(0);
    expect(twice.lines).toHaveLength(1);
    expect(first(twice).quantity).toBe(4);
  });

  it("разные модификаторы — разные строки", () => {
    const plain = addLine(EMPTY_CART, line);
    const cheese = addLine(plain, { ...line, modifierOptionIds: ["cheese"] });

    expect(cheese.lines).toHaveLength(2);
    expect(first(cheese).key).not.toBe(cheese.lines[1]?.key);
  });

  it("setQuantity(0) удаляет, больше 99 — обрезает", () => {
    const once = addLine(EMPTY_CART, line);
    const key = first(once).key;

    expect(setQuantity(once, key, 0).lines).toHaveLength(0);
    expect(first(setQuantity(once, key, 200)).quantity).toBe(99);
    expect(removeLine(once, key).lines).toHaveLength(0);
    expect(clampQuantity(Number.NaN)).toBe(1);
  });

  it("считает количество и сумму для отображения", () => {
    const cart = addLine(addLine(EMPTY_CART, line), { ...line, itemId: "p-2" });
    expect(itemCount(cart)).toBe(4);
    expect(subtotalMinor(cart)).toBe(1160000);
  });
});
