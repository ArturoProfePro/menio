import { clearClientOrderId, getOrCreateClientOrderId, type KeyValueStorage } from "./idempotency";
import { buildOrderPayload, type CheckoutInput, type OrderApi, type OrderView } from "./order";

/**
 * Отправляет заказ с устойчивым client_order_id.
 *
 * Ключ удаляется только после того, как сервер подтвердил заказ. При ошибке
 * сети или pos_unavailable он остаётся: повторный тап/retry вернёт тот же заказ,
 * а не создаст второй.
 */
export async function submitCheckout(
  api: OrderApi,
  storage: KeyValueStorage,
  input: CheckoutInput,
  signal?: AbortSignal,
): Promise<OrderView> {
  const clientOrderId = getOrCreateClientOrderId(storage);
  const payload = buildOrderPayload(input, clientOrderId);
  const order = await api.createOrder(payload, signal);

  if (order.status !== "created" && order.status !== "pos_unavailable") {
    clearClientOrderId(storage);
  }
  return order;
}
