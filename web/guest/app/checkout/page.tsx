"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useState } from "react";

import { useCart } from "../../cart";
import { formatMinor } from "../../cart/money";
import { submitCheckout } from "../../checkout";
import { validateCustomerName } from "../../checkout/order";
import type { OrderApi } from "../../checkout/order";
import { createPublicOrder, getPublicOrder } from "../../lib/api";
import styles from "./checkout.module.css";

export const dynamic = "force-dynamic";

export default function CheckoutPage() {
  const router = useRouter();
  const search = useSearchParams();
  const { cart, count, subtotalMinor, clear } = useCart();
  const [error, setError] = useState<string | null>(null);
  const [pending, setPending] = useState(false);
  const [customerName, setCustomerName] = useState("");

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
    const nameError = validateCustomerName(customerName);
    if (nameError) {
      setError(nameError);
      return;
    }
    const name = customerName.trim();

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
        customerName: name,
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
    <main className={styles.page}>
      <p className={styles.eyebrow}>{table ? `Стол ${table}` : "Чекаут"}</p>
      <h1 className={styles.title}>Оформление заказа</h1>

      {cart.lines.length === 0 ? (
        <p className={styles.empty}>Корзина пуста.</p>
      ) : (
        <ul className={styles.items}>
          {cart.lines.map((line) => (
            <li key={line.key} className={styles.item}>
              <span className={styles.itemName}>
                {line.name} × {line.quantity}
              </span>
              <span className={styles.itemPrice}>
                {line.displayUnitPrice} {line.currency}
              </span>
            </li>
          ))}
        </ul>
      )}

      <label className={styles.field}>
        <span className={styles.label}>Как вас зовут?</span>
        <input
          className={styles.input}
          value={customerName}
          onChange={(event) => setCustomerName(event.target.value)}
          placeholder="Алия"
          maxLength={40}
          minLength={2}
          autoComplete="given-name"
          inputMode="text"
          required
        />
        <span className={styles.hint}>Имя увидят на кухне и на экране готовности</span>
      </label>

      <div className={styles.summary}>
        <span>Позиций: {count}</span>
        <strong className={styles.summaryTotal}>{formatMinor(subtotalMinor, "KZT")}</strong>
      </div>

      {error ? (
        <p className={styles.error} role="alert">
          {error}
        </p>
      ) : null}

      <button
        type="button"
        className={styles.submit}
        disabled={pending || cart.lines.length === 0}
        onClick={submit}
      >
        {pending ? "Отправляем…" : "Заказать"}
      </button>

      {tenantSlug ? (
        <Link className={styles.back} href={`/${tenantSlug}`}>
          Вернуться в меню
        </Link>
      ) : null}
    </main>
  );
}
