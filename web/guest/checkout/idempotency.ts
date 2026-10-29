export const CLIENT_ORDER_KEY = "menio:client_order_id";

export interface KeyValueStorage {
  getItem(key: string): string | null;
  setItem(key: string, value: string): void;
  removeItem(key: string): void;
}

function randomId(): string {
  if (typeof crypto !== "undefined" && typeof crypto.randomUUID === "function") {
    return crypto.randomUUID();
  }
  return `order-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 10)}`;
}

/**
 * Один client_order_id на попытку чекаута. Двойной тап до ответа сервера
 * читает тот же id из storage, поэтому сервер видит один заказ.
 */
export function getOrCreateClientOrderId(storage: KeyValueStorage): string {
  const existing = storage.getItem(CLIENT_ORDER_KEY);
  if (existing) return existing;

  const id = randomId();
  storage.setItem(CLIENT_ORDER_KEY, id);
  return id;
}

export function clearClientOrderId(storage: KeyValueStorage): void {
  storage.removeItem(CLIENT_ORDER_KEY);
}
