import { formatMoney, type AnalyticsSummary } from "./analytics";

export function AnalyticsCards({ summary }: { summary: AnalyticsSummary }) {
  return (
    <section>
      <h1>Аналитика</h1>
      <dl>
        <div>
          <dt>Заказов</dt>
          <dd>{summary.orders}</dd>
        </div>
        <div>
          <dt>Выручка</dt>
          <dd>{formatMoney(summary.revenue)}</dd>
        </div>
        <div>
          <dt>Средний чек</dt>
          <dd>{formatMoney(summary.averageCheck)}</dd>
        </div>
      </dl>

      <h2>Топ-10 позиций</h2>
      {summary.topItems.length === 0 ? (
        <p>Пока нет данных</p>
      ) : (
        <ol>
          {summary.topItems.map((item) => (
            <li key={item.name}>
              {item.name} — {item.quantity} шт., {formatMoney(item.revenue)}
            </li>
          ))}
        </ol>
      )}
    </section>
  );
}
