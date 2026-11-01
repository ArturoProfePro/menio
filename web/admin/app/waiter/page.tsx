"use client";

import Link from "next/link";
import { useMemo } from "react";

import { getOrderApi, listOrdersApi, setOrderStatusApi } from "../../lib/api";
import { todayRange } from "../../lib/dates";
import { prettyTenant } from "../../lib/format";
import { useSession } from "../../lib/useSession";
import { WaiterBoard, type WaiterApi } from "../../waiter/WaiterBoard";
import styles from "../../waiter/waiter.module.css";

export default function WaiterPage() {
  const session = useSession();

  const api = useMemo<WaiterApi | null>(() => {
    if (!session) return null;
    const token = session.accessToken;
    return {
      listToday: () => {
        const range = todayRange();
        return listOrdersApi(token, { ...range, status: "", table: "" });
      },
      getOrder: (orderId) => getOrderApi(token, orderId),
      setStatus: (orderId, status) => setOrderStatusApi(token, orderId, status),
    };
  }, [session]);

  if (!session || !api) {
    return (
      <main className={styles.gate}>
        <div className={styles.gateCard}>
          <div className={styles.gateMark}>m</div>
          <h1>Приложение официанта</h1>
          <p>Войдите в кабинет на этом устройстве, чтобы открыть заказы зала.</p>
          <Link href="/login">Войти</Link>
        </div>
      </main>
    );
  }

  return <WaiterBoard api={api} tenantName={prettyTenant(session.tenantSlug)} />;
}
