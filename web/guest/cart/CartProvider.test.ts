import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";

import { CartProvider, useCart } from "./CartProvider";
import { createCartStore } from "./store";
import { MemoryStorage } from "./testStorage";

function Probe() {
  const { count, subtotalMinor } = useCart();
  return createElement("span", null, `${count}:${subtotalMinor}`);
}

describe("CartProvider", () => {
  it("на сервере отдаёт пустой snapshot без localStorage", () => {
    const store = createCartStore(new MemoryStorage());
    store.add({
      itemId: "p-1",
      name: "Плов",
      currency: "KZT",
      quantity: 2,
      displayUnitPrice: "2900.00",
      modifierOptionIds: [],
    });

    const html = renderToStaticMarkup(
      createElement(CartProvider, { store }, createElement(Probe)),
    );

    expect(html).toContain("0:0");
  });
});
