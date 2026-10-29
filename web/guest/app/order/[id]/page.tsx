"use client";

import Link from "next/link";
import { useParams, useSearchParams } from "next/navigation";
import { useEffect, useState } from "react";

import { OrderStatusCard } from "../../../checkout";
import type { OrderView } from "../../../checkout/order";
import { getPublicOrder } from "../../../lib/api";
import styles from "../order.module.css";

export const dynamic = "force-dynamic";

export default function OrderPage() {
  const params = useParams<{ id: string }>();
  const search = useSearchParams();
  const tenant = search.get("tenant") ?? "";
  const orderId = params.id;
  const [order, setOrder] = useState<OrderView | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!tenant || !orderId) return;
    let active = true;

    const tick = async () => {
      try {
        const next = await getPublicOrder(tenant, orderId);
        if (active) {
          setOrder(next);
          setError(null);
        }
      } catch {
        if (active) setError("Не удалось получить статус заказа.");
      }
    };

    void tick();
    const timer = setInterval(tick, 2000);
    return () => {
      active = false;
      clearInterval(timer);
    };
  }, [orderId, tenant]);

  return (
    <main className={styles.page}>
      <div className={styles.card}>
        {order ? (
          <OrderStatusCard order={order} />
        ) : (
          <p>{error ?? "Загружаем статус заказа…"}</p>
        )}
        {tenant ? <Link href={`/${tenant}`}>Вернуться в меню</Link> : null}
      </div>
    </main>
  );
}
