"use client";

import { useEffect, useState } from "react";

import { listOrdersApi } from "../../lib/api";
import type { OrderRow } from "../../orders/orders";
import { useSession } from "../../lib/useSession";
import styles from "./screen.module.css";

const REFRESH_MS = 3000;
const READY = new Set(["ready", "completed"]);

function today(): string {
  return new Date().toLocaleDateString("sv-SE");
}

export default function ScreenPage() {
  const session = useSession();
  const [rows, setRows] = useState<OrderRow[]>([]);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    if (!session) return;
    let active = true;
    const date = today();

    async function load() {
      try {
        const next = await listOrdersApi(session!.accessToken, {
          dateFrom: date,
          dateTo: date,
          status: "",
          table: "",
        });
        if (active) {
          setRows(next);
          setFailed(false);
        }
      } catch {
        if (active) setFailed(true);
      }
    }

    void load();
    const timer = setInterval(load, REFRESH_MS);
    return () => {
      active = false;
      clearInterval(timer);
    };
  }, [session]);

  if (!session) {
    return (
      <main className={styles.gate}>
        <p>Войдите в кабинет на этом устройстве и откройте /screen снова.</p>
      </main>
    );
  }

  const cooking = rows.filter((row) => !READY.has(row.status));
  const ready = rows.filter((row) => READY.has(row.status));

  return (
    <main className={styles.board}>
      <header className={styles.header}>
        <h1>Заказы</h1>
        <span className={styles.clock}>{new Date().toLocaleTimeString("ru-RU", { hour: "2-digit", minute: "2-digit" })}</span>
      </header>

      {failed ? <p className={styles.offline}>нет связи с сервером, повторяем…</p> : null}

      <section className={styles.columns}>
        <div className={styles.column}>
          <h2 className={styles.columnTitle}>Готовится</h2>
          <div className={styles.list}>
            {cooking.map((row) => (
              <article key={row.id} className={styles.card}>
                <span className={styles.table}>{row.tableLabel ?? "—"}</span>
                <span className={styles.name}>{row.customerName ?? "Гость"}</span>
                <span className={styles.meta}>{row.itemsCount} поз.</span>
              </article>
            ))}
            {cooking.length === 0 ? <p className={styles.empty}>Пока пусто</p> : null}
          </div>
        </div>

        <div className={`${styles.column} ${styles.readyColumn}`}>
          <h2 className={styles.columnTitle}>Готово</h2>
          <div className={styles.list}>
            {ready.map((row) => (
              <article key={row.id} className={`${styles.card} ${styles.ready}`}>
                <span className={styles.table}>{row.tableLabel ?? "—"}</span>
                <span className={styles.name}>{row.customerName ?? "Гость"}</span>
                <span className={styles.meta}>{row.itemsCount} поз.</span>
              </article>
            ))}
            {ready.length === 0 ? <p className={styles.empty}>Пока пусто</p> : null}
          </div>
        </div>
      </section>
    </main>
  );
}
