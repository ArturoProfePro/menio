"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import type { KitchenStatus, StaffOrderDetail } from "../lib/api";
import type { OrderRow } from "../orders/orders";
import {
  WAITER_TABS,
  ageLabel,
  backAction,
  canCancel,
  filterForTab,
  nextAction,
  shortOrderId,
  statusLabel,
  statusTone,
  type WaiterTab,
} from "./waiter";
import styles from "./waiter.module.css";

export type WaiterApi = {
  listToday(): Promise<OrderRow[]>;
  getOrder(orderId: string): Promise<StaffOrderDetail>;
  setStatus(orderId: string, status: KitchenStatus): Promise<void>;
};

const REFRESH_MS = 3000;

function clock(value: Date): string {
  return value.toLocaleTimeString("ru-RU", { hour: "2-digit", minute: "2-digit" });
}

function dateLabel(value: Date): string {
  return value.toLocaleDateString("ru-RU", { day: "numeric", month: "long" });
}

export function WaiterBoard({ api, tenantName }: { api: WaiterApi; tenantName: string }) {
  const [rows, setRows] = useState<OrderRow[]>([]);
  const [tab, setTab] = useState<WaiterTab>("active");
  const [now, setNow] = useState(() => new Date());
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [pendingId, setPendingId] = useState<string | null>(null);
  const [openId, setOpenId] = useState<string | null>(null);
  const [details, setDetails] = useState<Record<string, StaffOrderDetail | undefined>>({});
  const [refreshKey, setRefreshKey] = useState(0);

  useEffect(() => {
    const timer = window.setInterval(() => setNow(new Date()), 15000);
    return () => window.clearInterval(timer);
  }, []);

  useEffect(() => {
    let active = true;

    async function load() {
      try {
        const next = await api.listToday();
        if (!active) return;
        setRows(next);
        setError(null);
      } catch {
        if (active) setError("Нет связи с сервером. Повторяем…");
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
  }, [api, refreshKey]);

  async function update(orderId: string, status: KitchenStatus) {
    setPendingId(orderId);
    setError(null);
    try {
      await api.setStatus(orderId, status);
      setRefreshKey((value) => value + 1);
    } catch {
      setError("Не удалось изменить статус. Попробуйте ещё раз.");
    } finally {
      setPendingId(null);
    }
  }

  async function cancel(order: OrderRow) {
    if (!window.confirm(`Отменить заказ #${shortOrderId(order.id)}?`)) return;
    await update(order.id, "cancelled");
  }

  async function toggleDetails(orderId: string) {
    if (openId === orderId) {
      setOpenId(null);
      return;
    }
    setOpenId(orderId);
    if (details[orderId]) return;
    try {
      const detail = await api.getOrder(orderId);
      setDetails((current) => ({ ...current, [orderId]: detail }));
    } catch {
      setError("Не удалось загрузить состав заказа.");
    }
  }

  const counts = {
    active: filterForTab(rows, "active").length,
    ready: filterForTab(rows, "ready").length,
    done: filterForTab(rows, "done").length,
  };
  const visible = filterForTab(rows, tab);

  return (
    <main className={styles.page}>
      <header className={styles.topbar}>
        <span className={styles.brand}>
          <span className={styles.brandMark}>m</span>
          <span>
            <strong>menio</strong>
            <small>официант</small>
          </span>
        </span>
        <span className={styles.shift}>
          <span className={styles.liveDot} />
          {clock(now)} · {dateLabel(now)}
        </span>
      </header>

      <section className={styles.hero}>
        <div>
          <p className={styles.eyebrow}>Смена · {tenantName}</p>
          <h1>Заказы зала</h1>
          <p className={styles.lead}>
            Принимайте, отмечайте готовность и выдавайте заказы гостям. Экран
            обновляется сам.
          </p>
        </div>
        <div className={styles.summary}>
          <div className={styles.summaryItem}>
            <strong>{counts.active}</strong>
            <span>в работе</span>
          </div>
          <div className={styles.summaryItem} data-accent="ready">
            <strong>{counts.ready}</strong>
            <span>к выдаче</span>
          </div>
          <div className={styles.summaryItem}>
            <strong>{counts.done}</strong>
            <span>выдано</span>
          </div>
        </div>
      </section>

      <nav className={styles.tabs} aria-label="Фильтр заказов">
        {WAITER_TABS.map((item) => (
          <button
            className={styles.tab}
            data-active={tab === item.id}
            key={item.id}
            type="button"
            onClick={() => setTab(item.id)}
          >
            {item.label}
            <span>{counts[item.id]}</span>
          </button>
        ))}
      </nav>

      {error ? (
        <div className={styles.alert} role="alert">
          <span>!</span>
          {error}
        </div>
      ) : null}

      {loading && rows.length === 0 ? (
        <p className={styles.empty}>Загружаем заказы смены…</p>
      ) : visible.length === 0 ? (
        <p className={styles.empty}>
          {tab === "active"
            ? "Новых заказов нет — можно выдохнуть."
            : tab === "ready"
              ? "Готовых к выдаче заказов нет."
              : "Пока ничего не выдано."}
        </p>
      ) : (
        <section className={styles.list} aria-label="Заказы">
          {visible.map((order) => {
            const action = nextAction(order.status);
            const back = backAction(order.status);
            const tone = statusTone(order.status);
            const pending = pendingId === order.id;
            const opened = openId === order.id;
            const detail = details[order.id];

            return (
              <article
                className={styles.card}
                data-order-id={order.id}
                data-status={order.status}
                data-tone={tone}
                key={order.id}
              >
                <div className={styles.cardTop}>
                  <div className={styles.table}>
                    <span>Стол</span>
                    <strong>{order.tableLabel ?? "—"}</strong>
                  </div>
                  <div className={styles.guest}>
                    <strong>{order.customerName?.trim() || "Гость"}</strong>
                    <span>
                      #{shortOrderId(order.id)} · {clock(new Date(order.createdAt))}
                    </span>
                  </div>
                  <span className={styles.badge} data-tone={tone}>
                    {statusLabel(order.status)}
                  </span>
                </div>

                <div className={styles.meta}>
                  <span>{order.itemsCount} поз.</span>
                  <span>
                    {order.total} {order.currency}
                  </span>
                  <span>{ageLabel(order.createdAt, now.getTime())}</span>
                </div>

                <div className={styles.actions}>
                  {action ? (
                    <button
                      className={styles.primary}
                      type="button"
                      disabled={pending}
                      onClick={() => void update(order.id, action.status)}
                    >
                      {pending ? "Обновляем…" : action.label}
                    </button>
                  ) : null}
                  {back ? (
                    <button
                      className={styles.secondary}
                      type="button"
                      disabled={pending}
                      onClick={() => void update(order.id, back.status)}
                    >
                      {back.label}
                    </button>
                  ) : null}
                  {canCancel(order.status) ? (
                    <button
                      className={styles.danger}
                      type="button"
                      disabled={pending}
                      onClick={() => void cancel(order)}
                    >
                      Отменить
                    </button>
                  ) : null}
                  <button
                    className={styles.detailsButton}
                    type="button"
                    aria-expanded={opened}
                    onClick={() => void toggleDetails(order.id)}
                  >
                    {opened ? "Скрыть состав" : "Состав"}
                  </button>
                </div>

                {opened ? (
                  <div className={styles.details}>
                    {detail ? (
                      <ul>
                        {detail.lines.map((line) => (
                          <li key={`${line.name}-${line.quantity}`}>
                            <span>
                              {line.name} × {line.quantity}
                            </span>
                            <strong>
                              {line.lineTotal} {line.currency}
                            </strong>
                          </li>
                        ))}
                      </ul>
                    ) : (
                      <p>Загружаем состав…</p>
                    )}
                  </div>
                ) : null}
              </article>
            );
          })}
        </section>
      )}

      <footer className={styles.footer}>
        <span>Обновление каждые 3 секунды · {dateLabel(now)}</span>
        <span className={styles.footerLinks}>
          <Link href="/screen">ТВ-экран</Link>
          <Link href="/venues">Кабинет</Link>
        </span>
      </footer>
    </main>
  );
}
