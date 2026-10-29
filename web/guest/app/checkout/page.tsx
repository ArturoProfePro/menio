"use client";

import { useRouter, useSearchParams } from "next/navigation";
import { useState } from "react";

import { useCart } from "../../cart";
import { formatMinor } from "../../cart/money";
import { submitCheckout } from "../../checkout";
import type { OrderApi } from "../../checkout/order";
import { createPublicOrder, getPublicOrder } from "../../lib/api";

export const dynamic = "force-dynamic";

export default function CheckoutPage() {
  const router = useRouter();
  const search = useSearchParams();
  const { cart, count, subtotalMinor, clear } = useCart();
  const [error, setError] = useState<string | null>(null);
  const [pending, setPending] = useState(false);

  const tenantSlug = search.get("tenant") ?? "";
  const venueId = search.get("venue") ?? "";
  const table = search.get("table") ?? undefined;

  async function submit() {
    if (!tenantSlug || !venueId) {
      setError("Не найден тенант или точка. Откройте меню по QR-коду.");
      return;
    }
    if (cart.lines.length === 0) {
      setError("Корзина пуста.");
      return;
    }

    setPending(true);
    setError(null);
    try {
      const api: OrderApi = {
        createOrder: (payload) => createPublicOrder(tenantSlug, payload),
        getOrder: (orderId) => getPublicOrder(tenantSlug, orderId),
      };
      const order = await submitCheckout(api, window.localStorage, {
        venueId,
        tableLabel: table,
        lines: cart.lines.map((line) => ({
          posId: line.itemId,
          quantity: line.quantity,
          modifierOptionIds: line.modifierOptionIds,
        })),
      });
      clear();
      router.push(`/order/${order.id}?tenant=${encodeURIComponent(tenantSlug)}`);
    } catch {
      setError("Не удалось оформить заказ. Попробуйте ещё раз или позовите официанта.");
    } finally {
      setPending(false);
    }
  }

  return (
    <main>
      <h1>Оформление заказа</h1>
      {table ? <p>Стол {table}</p> : null}

      {cart.lines.length === 0 ? (
        <p>Корзина пуста.</p>
      ) : (
        <ul>
          {cart.lines.map((line) => (
            <li key={line.key}>
              {line.name} × {line.quantity} — {line.displayUnitPrice} {line.currency}
            </li>
          ))}
        </ul>
      )}

      <p>
        Позиций: {count}. Итого: {formatMinor(subtotalMinor, "KZT")}
      </p>

      {error ? <p role="alert">{error}</p> : null}

      <button type="button" disabled={pending || cart.lines.length === 0} onClick={submit}>
        {pending ? "Отправляем…" : "Заказать"}
      </button>
    </main>
  );
}
