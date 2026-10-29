import { parseMoneyToMinor } from "./money";
import { createLineKey, type CartLine, type CartState } from "./storage";

export type NewCartLine = Omit<CartLine, "key"> & { key?: string };

export function clampQuantity(quantity: number): number {
  if (!Number.isFinite(quantity)) return 1;
  return Math.max(1, Math.min(99, Math.trunc(quantity)));
}

export function addLine(cart: CartState, line: NewCartLine): CartState {
  const key = createLineKey(line.itemId, line.modifierOptionIds);
  const existing = cart.lines.find((current) => current.key === key);

  if (!existing) {
    return {
      ...cart,
      lines: [...cart.lines, { ...line, key, quantity: clampQuantity(line.quantity) }],
    };
  }

  return {
    ...cart,
    lines: cart.lines.map((current) =>
      current.key === key
        ? { ...current, quantity: clampQuantity(current.quantity + line.quantity) }
        : current,
    ),
  };
}

export function setQuantity(cart: CartState, key: string, quantity: number): CartState {
  if (quantity < 1) return removeLine(cart, key);

  return {
    ...cart,
    lines: cart.lines.map((line) =>
      line.key === key ? { ...line, quantity: clampQuantity(quantity) } : line,
    ),
  };
}

export function removeLine(cart: CartState, key: string): CartState {
  return { ...cart, lines: cart.lines.filter((line) => line.key !== key) };
}

/** Только для отображения; сервер всё равно пересчитывает по БД. */
export function subtotalMinor(cart: CartState): number {
  return cart.lines.reduce(
    (sum, line) => sum + parseMoneyToMinor(line.displayUnitPrice) * line.quantity,
    0,
  );
}

export function itemCount(cart: CartState): number {
  return cart.lines.reduce((sum, line) => sum + line.quantity, 0);
}
