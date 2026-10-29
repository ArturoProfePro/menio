import type { CSSProperties } from "react";

import { EmptyState } from "../components/Feedback";
import { PageHeader } from "../components/PageHeader";
import { formatMoney, type AnalyticsSummary } from "./analytics";

export function AnalyticsCards({
  summary,
  period,
}: {
  summary: AnalyticsSummary;
  period?: string;
}) {
  const maxQuantity = Math.max(...summary.topItems.map((item) => item.quantity), 1);

  return (
    <section>
      <PageHeader
        eyebrow="Цифры"
        title="Аналитика"
        description="Выручка, средний чек и позиции, которые держат меню."
        actions={
          period ? <span className="badge badge-gold">{period}</span> : undefined
        }
      />

      <div className="stat-grid">
        <article className="stat-card">
          <p className="stat-label">Заказов</p>
          <p className="stat-value">{summary.orders}</p>
          <p className="stat-hint">За выбранный период</p>
        </article>
        <article className="stat-card">
          <p className="stat-label">Выручка</p>
          <p className="stat-value">{formatMoney(summary.revenue)}</p>
          <p className="stat-hint">По принятым заказам</p>
        </article>
        <article className="stat-card">
          <p className="stat-label">Средний чек</p>
          <p className="stat-value">{formatMoney(summary.averageCheck)}</p>
          <p className="stat-hint">На один заказ</p>
        </article>
      </div>

      <div className="card">
        <div className="card-head">
          <div>
            <h2>Топ-10 позиций</h2>
            <p>По количеству проданных порций</p>
          </div>
          {period ? <span className="hint">{period}</span> : null}
        </div>
        {summary.topItems.length === 0 ? (
          <EmptyState title="Пока нет данных" hint="Аналитика появится после первых заказов." />
        ) : (
          <div className="card-body">
            <ol className="rank-list">
              {summary.topItems.map((item, index) => (
                <li className="rank-row" key={item.name}>
                  <div className="rank-main">
                    <span className="rank-name">
                      <span className="rank-index">{index + 1}</span>
                      {item.name}
                    </span>
                    <span className="rank-meta">
                      {item.quantity} шт. · {formatMoney(item.revenue)}
                    </span>
                  </div>
                  <div
                    className="rank-bar"
                    role="img"
                    aria-label={`${item.name}: ${item.quantity} шт.`}
                  >
                    <div
                      className="rank-fill"
                      style={
                        {
                          "--rank-width": `${Math.max(4, Math.round((item.quantity / maxQuantity) * 100))}%`,
                        } as CSSProperties
                      }
                    />
                  </div>
                </li>
              ))}
            </ol>
          </div>
        )}
      </div>
    </section>
  );
}
