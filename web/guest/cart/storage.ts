/**
 * Хранение корзины в localStorage.
 *
 * Формат версионирован. Битый JSON, старая версия или невалидная строка
 * сбрасывают корзину в пустую, а не ломают гостевую страницу.
 */

export const CART_STORAGE_KEY = "menio:cart:v1";

export type CartLine = {
  key: string;
  itemId: string;
  name: string;
  currency: string;
  quantity: number;
  displayUnitPrice: string;
  modifierOptionIds: string[];
};

export type CartState = {
  version: 1;
  lines: CartLine[];
};

export const EMPTY_CART: CartState = { version: 1, lines: [] };

export interface StorageLike {
  getItem(key: string): string | null;
  setItem(key: string, value: string): void;
  removeItem(key: string): void;
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function isCartLine(value: unknown): value is CartLine {
  if (!isRecord(value)) return false;
  return (
    typeof value.key === "string" &&
    typeof value.itemId === "string" &&
    typeof value.name === "string" &&
    typeof value.currency === "string" &&
    Number.isInteger(value.quantity) &&
    typeof value.quantity === "number" &&
    value.quantity >= 1 &&
    value.quantity <= 99 &&
    typeof value.displayUnitPrice === "string" &&
    Array.isArray(value.modifierOptionIds) &&
    value.modifierOptionIds.every((id) => typeof id === "string")
  );
}

export function createLineKey(itemId: string, modifierOptionIds: readonly string[]): string {
  return `${itemId}|${[...modifierOptionIds].sort().join(",")}`;
}

export function loadCart(storage?: StorageLike | null): CartState {
  if (!storage) return EMPTY_CART;

  try {
    const raw = storage.getItem(CART_STORAGE_KEY);
    if (!raw) return EMPTY_CART;

    const parsed: unknown = JSON.parse(raw);
    if (!isRecord(parsed) || parsed.version !== 1 || !Array.isArray(parsed.lines)) {
      return EMPTY_CART;
    }
    if (!parsed.lines.every(isCartLine)) return EMPTY_CART;

    return { version: 1, lines: parsed.lines };
  } catch {
    return EMPTY_CART;
  }
}

export function saveCart(cart: CartState, storage?: StorageLike | null): void {
  storage?.setItem(CART_STORAGE_KEY, JSON.stringify(cart));
}

export function clearCart(storage?: StorageLike | null): void {
  storage?.removeItem(CART_STORAGE_KEY);
}
