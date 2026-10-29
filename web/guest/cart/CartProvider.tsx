"use client";

import { createContext, useContext, useSyncExternalStore, type ReactNode } from "react";

import { itemCount, subtotalMinor } from "./cart";
import { defaultCartStore, type CartStore } from "./store";

const CartContext = createContext<CartStore | null>(null);

export function CartProvider({
  children,
  store = defaultCartStore,
}: {
  children?: ReactNode;
  store?: CartStore;
}) {
  return <CartContext.Provider value={store}>{children}</CartContext.Provider>;
}

export function useCart() {
  const store = useContext(CartContext);
  if (store === null) {
    throw new Error("useCart должен использоваться внутри CartProvider");
  }

  const cart = useSyncExternalStore(
    store.subscribe,
    store.getSnapshot,
    store.getServerSnapshot,
  );

  return {
    cart,
    count: itemCount(cart),
    subtotalMinor: subtotalMinor(cart),
    add: store.add,
    setQuantity: store.setQuantity,
    remove: store.remove,
    clear: store.clear,
  };
}
