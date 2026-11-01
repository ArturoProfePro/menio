"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { listOrdersApi } from "../../lib/api";
import { todayRange } from "../../lib/dates";
import { prettyTenant } from "../../lib/format";
import { useSession } from "../../lib/useSession";
import { orderNumber, splitScreenOrders } from "../../screen/orders";
import type { OrderRow } from "../../orders/orders";
import styles from "./screen.module.css";

const REFRESH_MS = 2500;

function clock(value: Date): string {
  return value.toLocaleTimeString("ru-RU", { hour: "2-digit", minute: "2-digit" });
}

function dateLabel(value: Date): string {
  return value.toLocaleDateString("ru-RU", { day: "numeric", month: "long" });
}

export default function ScreenPage() {
  const session = useSession();
  const [rows, setRows] = useState<OrderRow[]>([]);
  const [failed, setFailed] = useState(false);
  const [loading, setLoading] = useState(true);
  const [now, setNow] = useState(() => new Date());
  const [updatedAt, setUpdatedAt] = useState<Date | null>(null);

  useEffect(() => {
    const timer = window.setInterval(() => setNow(new Date()), 10000);
    return () => window.clearInterval(timer);
  }, []);

  useEffect(() => {
    if (!session) return;
    const token = session.accessToken;
    let active = true;

    async function load() {
      const range = todayRange();
      try {
        const next = await listOrdersApi(token, { ...range, status: "", table: "" });
        if (!active) return;
        setRows(next);
        setFailed(false);
        setUpdatedAt(new Date());
      } catch {
        if (active) setFailed(true);
      } finally {
        if (active) setLoading(false);
      }
    }

    void load();
    const timer = window.setInterval(load, REFRESH_MS);
    return () => {
      active = false;
      window.clearInterval(timer);
    };
  }, [session]);

  async function fullScreen() {
    try {
      await document.documentElement.requestFullscreen();
    } catch {
      // Браузер может запретить fullscreen без жеста — не ломаем экран.
    }
  }

  if (!session) {
    return (
      <main className={styles.gate}>
        <div className={styles.gateCard}>
          <div className={styles.gateMark}>m</div>
          <h1>Экран готовности</h1>
          <p>
            Откройте кабинет на этом устройстве и войдите — экран запомнит
            сессию.
          </p>
          <Link href="/login">Войти в кабинет</Link>
        </div>
      </main>
    );
  }

  const { cooking, ready } = splitScreenOrders(rows);
  const tenant = prettyTenant(session.tenantSlug);

  return (
    <main className={styles.board}>
      <header className={styles.topbar}>
        <div className={styles.brand}>
          <span className={styles.brandMark}>m</span>
          <span>
            <strong>menio</strong>
            <small>готовность заказов</small>
          </span>
        </div>
        <div className={styles.screenTitle}>
          <span>{tenant} · {dateLabel(now)}</span>
          <strong>{clock(now)}</strong>
        </div>
        <button className={styles.fullscreen} type="button" onClick={() => void fullScreen()}>
          На весь экран
        </button>
      </header>

      {failed ? (
        <div className={styles.offline} role="status">
          <span className={styles.offlineDot} />
          Нет связи с сервером — повторяем каждые 2,5 секунды
        </div>
      ) : null}

      <section className={styles.columns}>
        <div className={styles.column} data-kind="cooking" aria-live="polite">
          <header className={styles.columnHead}>
            <span className={styles.columnDot} />
            <h2>Готовится</h2>
            <span className={styles.count}>{cooking.length}</span>
          </header>
          <div className={styles.list}>
            {loading && rows.length === 0 ? (
              <p className={styles.empty}>Загружаем заказы…</p>
            ) : cooking.length === 0 ? (
              <p className={styles.empty}>Новых заказов нет</p>
            ) : (
              cooking.map((order) => (
                <article className={styles.card} data-screen-status={order.status} key={order.id}>
                  <span className={styles.table}>Стол {order.tableLabel ?? "—"}</span>
                  <span className={styles.number}>#{orderNumber(order.id)}</span>
                  <strong className={styles.name}>{order.customerName?.trim() || "Гость"}</strong>
                  <span className={styles.meta}>{order.itemsCount} поз.</span>
                </article>
              ))
            )}
          </div>
        </div>

        <div className={styles.column} data-kind="ready" aria-live="polite">
          <header className={styles.columnHead}>
            <span className={styles.columnDot} />
            <h2>Готово к выдаче</h2>
            <span className={styles.count}>{ready.length}</span>
          </header>
          <div className={styles.list}>
            {ready.length === 0 ? (
              <p className={styles.empty}>Как только заказ будет готов, он появится здесь</p>
            ) : (
              ready.map((order) => (
                <article className={`${styles.card} ${styles.ready}`} data-screen-status={order.status} key={order.id}>
                  <span className={styles.table}>Стол {order.tableLabel ?? "—"}</span>
                  <span className={styles.number}>#{orderNumber(order.id)}</span>
                  <strong className={styles.name}>{order.customerName?.trim() || "Гость"}</strong>
                  <span className={styles.meta}>Готов · {order.itemsCount} поз.</span>
                </article>
              ))
            )}
          </div>
        </div>
      </section>

      <footer className={styles.footer}>
        <span>
          Обновление каждые 2,5 секунды
          {updatedAt ? ` · ${clock(updatedAt)}` : ""}
        </span>
        <span className={styles.footerLinks}>
          <Link href="/waiter">Официант</Link>
          <Link href="/venues">Кабинет</Link>
        </span>
      </footer>
    </main>
  );
}
