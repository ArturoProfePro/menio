import { addLine, itemCount, removeLine, setQuantity, subtotalMinor, type NewCartLine } from "./cart";
import {
  EMPTY_CART,
  clearCart,
  loadCart,
  saveCart,
  type CartState,
  type StorageLike,
} from "./storage";

export interface CartStore {
  getSnapshot(): CartState;
  getServerSnapshot(): CartState;
  subscribe(listener: () => void): () => void;
  add(line: NewCartLine): void;
  setQuantity(key: string, quantity: number): void;
  remove(key: string): void;
  clear(): void;
  count(): number;
  subtotalMinor(): number;
}

export function createCartStore(storage?: StorageLike | null): CartStore {
  let state = loadCart(storage);
  const listeners = new Set<() => void>();

  const emit = () => {
    for (const listener of listeners) listener();
  };
  const commit = (next: CartState) => {
    state = next;
    saveCart(next, storage);
    emit();
  };

  return {
    getSnapshot: () => state,
    getServerSnapshot: () => EMPTY_CART,
    subscribe: (listener) => {
      listeners.add(listener);
      return () => {
        listeners.delete(listener);
      };
    },
    add: (line) => commit(addLine(state, line)),
    setQuantity: (key, quantity) => commit(setQuantity(state, key, quantity)),
    remove: (key) => commit(removeLine(state, key)),
    clear: () => {
      clearCart(storage);
      state = EMPTY_CART;
      emit();
    },
    count: () => itemCount(state),
    subtotalMinor: () => subtotalMinor(state),
  };
}

export const defaultCartStore = createCartStore(
  typeof window === "undefined" ? null : window.localStorage,
);
