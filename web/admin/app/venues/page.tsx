"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import type { AnalyticsSummary } from "../../analytics/analytics";
import { QuickLink } from "../../components/AdminShell";
import { EmptyState, LoadingState } from "../../components/Feedback";
import { PageHeader } from "../../components/PageHeader";
import { StatusBadge } from "../../components/StatusBadge";
import { analyticsApi, listOrdersApi, listVenuesApi, type ApiVenue } from "../../lib/api";
import { currentMonthRange } from "../../lib/dates";
import { formatDateTime, monthLabel, prettyTenant, shortId } from "../../lib/format";
import { useSession } from "../../lib/useSession";
import type { OrderRow } from "../../orders/orders";

export default function VenuesPage() {
  const session = useSession();
  const [venues, setVenues] = useState<ApiVenue[]>([]);
  const [summary, setSummary] = useState<AnalyticsSummary | null>(null);
  const [orders, setOrders] = useState<OrderRow[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    if (!session) return;
    let active = true;
    const range = currentMonthRange();

    Promise.allSettled([
      listVenuesApi(session.accessToken),
      analyticsApi(session.accessToken, range.dateFrom, range.dateTo),
      listOrdersApi(session.accessToken, {
        ...range,
        status: "",
        table: "",
      }),
    ])
      .then(([venueResult, analyticsResult, ordersResult]) => {
        if (!active) return;
        if (venueResult.status === "fulfilled") setVenues(venueResult.value);
        if (analyticsResult.status === "fulfilled") setSummary(analyticsResult.value);
        if (ordersResult.status === "fulfilled") setOrders(ordersResult.value);
        if ([venueResult, analyticsResult, ordersResult].some((item) => item.status === "rejected")) {
          setError("Часть данных не загрузилась. Обновите страницу.");
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, [session]);

  if (!session) return <LoadingState label="Открываем кабинет…" />;

  const tenant = prettyTenant(session.tenantSlug);
  const recent = orders.slice(0, 5);

  return (
    <>
      <PageHeader
        eyebrow={monthLabel()}
        title="Обзор ресторана"
        description={`${tenant} · Алматы. Заказы, выручка и состояние меню на одном экране.`}
        actions={
          <>
            <Link className="btn btn-secondary" href="/menu">
              Меню
            </Link>
            <Link className="btn btn-primary" href="/orders">
              Открыть заказы
            </Link>
          </>
        }
      />

      {error ? (
        <div className="alert" role="alert">
          <span className="alert-mark">!</span>
          <div>{error}</div>
        </div>
      ) : null}

      <div className="stat-grid">
        <article className="stat-card">
          <p className="stat-label">Заказы за месяц</p>
          <p className="stat-value">{summary ? summary.orders : "—"}</p>
          <p className="stat-hint">
            Период: <strong>{monthLabel()}</strong>
          </p>
        </article>
        <article className="stat-card">
          <p className="stat-label">Выручка</p>
          <p className="stat-value">{summary ? `${summary.revenue} KZT` : "—"}</p>
          <p className="stat-hint">По принятым заказам</p>
        </article>
        <article className="stat-card">
          <p className="stat-label">Средний чек</p>
          <p className="stat-value">{summary ? `${summary.averageCheck} KZT` : "—"}</p>
          <p className="stat-hint">Без отменённых заказов</p>
        </article>
      </div>

      <div className="dashboard-grid">
        <section className="card">
          <div className="card-head">
            <div>
              <h2>Последние заказы</h2>
              <p>Свежие заказы со столов</p>
            </div>
            <Link href="/orders">Все заказы →</Link>
          </div>
          {loading ? (
            <LoadingState />
          ) : recent.length === 0 ? (
            <EmptyState
              title="Заказов пока нет"
              hint="Откройте QR-меню и оформите первый заказ — он появится здесь."
            />
          ) : (
            <div className="table-wrap">
              <table className="data-table recent-orders-table">
                <thead>
                  <tr>
                    <th>Заказ</th>
                    <th>Стол</th>
                    <th>Сумма</th>
                    <th>Статус</th>
                  </tr>
                </thead>
                <tbody>
                  {recent.map((order) => (
                    <tr key={order.id}>
                      <td>
                        <div className="cell-title">
                          <strong className="mono" title={order.id}>
                            #{shortId(order.id)}
                          </strong>
                          <small>{formatDateTime(order.createdAt)}</small>
                        </div>
                      </td>
                      <td>{order.tableLabel ?? "—"}</td>
                      <td className="money">
                        {order.total} {order.currency}
                      </td>
                      <td>
                        <StatusBadge status={order.status} />
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </section>

        <div className="dash-side">
          <section className="card">
            <div className="card-head">
              <div>
                <h2>Быстрые действия</h2>
                <p>То, что нужно в смену</p>
              </div>
            </div>
            <div className="quick-list">
              <QuickLink href="/waiter" title="Официант" hint="Заказы зала и выдача" />
              <QuickLink href="/screen" title="ТВ-экран" hint="Готовность заказов" />
              <QuickLink href="/menu" title="Меню" hint="Цены, стоп-лист и видимость" />
              <QuickLink href="/analytics" title="Аналитика" hint="Выручка и топ позиций" />
              <QuickLink href="/onboarding" title="Подключение POS" hint="Ключи и импорт меню" />
              <QuickLink href="/theme" title="Тема витрины" hint="Оформление гостевого меню" />
            </div>
          </section>

          <section className="card">
            <div className="card-head">
              <div>
                <h2>Точка</h2>
                <p>Ресторан на связи</p>
              </div>
              <span className="badge badge-gold">Демо</span>
            </div>
            <div className="card-body">
              {venues.length === 0 ? (
                <p className="hint">Точки ещё не загрузились.</p>
              ) : (
                <div className="venue-list">
                  {venues.map((venue) => (
                    <div className="venue-item" key={venue.id}>
                      <span className="venue-mark">{venue.name.charAt(0)}</span>
                      <span className="venue-copy">
                        <strong>{venue.name}</strong>
                        <small title={venue.id}>{shortId(venue.id, 12)}</small>
                      </span>
                      <span className="badge badge-success">
                        <span className="badge-dot" />
                        активна
                      </span>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </section>
        </div>
      </div>
    </>
  );
}
