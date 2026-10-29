"use client";

import { useMemo, useState } from "react";

import {
  exportCsvHref,
  filterOrders,
  validateOrderFilter,
  type OrderFilter,
  type OrderRow,
} from "./orders";

const DEFAULT_FILTER: OrderFilter = {
  dateFrom: "2026-10-01",
  dateTo: "2026-10-31",
  status: "",
  table: "",
};

export function OrderHistoryTable({
  rows,
  csvBaseUrl = "/api/v1/orders/export.csv",
  onExport,
}: {
  rows: OrderRow[];
  csvBaseUrl?: string;
  onExport?: (filter: OrderFilter) => void;
}) {
  const [filter, setFilter] = useState<OrderFilter>(DEFAULT_FILTER);
  const errors = validateOrderFilter(filter);
  const visible = useMemo(
    () => (errors.length === 0 ? filterOrders(rows, filter) : []),
    [rows, filter, errors.length],
  );

  function change(field: keyof OrderFilter, value: string) {
    setFilter((current) => ({ ...current, [field]: value }));
  }

  return (
    <section>
      <h1>История заказов</h1>

      <div>
        <label>
          С
          <input
            type="date"
            value={filter.dateFrom}
            onChange={(event) => change("dateFrom", event.target.value)}
          />
        </label>
        <label>
          По
          <input
            type="date"
            value={filter.dateTo}
            onChange={(event) => change("dateTo", event.target.value)}
          />
        </label>
        <label>
          Статус
          <select value={filter.status} onChange={(event) => change("status", event.target.value)}>
            <option value="">Все</option>
            <option value="accepted">Принят</option>
            <option value="cancelled">Отменён</option>
            <option value="pos_unavailable">POS недоступен</option>
          </select>
        </label>
        <label>
          Стол
          <input
            value={filter.table}
            onChange={(event) => change("table", event.target.value)}
          />
        </label>
      </div>

      {errors.length > 0 ? (
        <ul role="alert">
          {errors.map((error) => (
            <li key={error}>{error}</li>
          ))}
        </ul>
      ) : null}

      <p>Найдено: {visible.length}</p>
      <table>
        <thead>
          <tr>
            <th>Заказ</th>
            <th>Дата</th>
            <th>Стол</th>
            <th>Статус</th>
            <th>Сумма</th>
            <th>Позиций</th>
          </tr>
        </thead>
        <tbody>
          {visible.map((row) => (
            <tr key={row.id} data-order-id={row.id}>
              <td>{row.id}</td>
              <td>{row.createdAt}</td>
              <td>{row.tableLabel ?? "—"}</td>
              <td>{row.status}</td>
              <td>
                {row.total} {row.currency}
              </td>
              <td>{row.itemsCount}</td>
            </tr>
          ))}
        </tbody>
      </table>

      {onExport ? (
        <button type="button" onClick={() => onExport(filter)}>
          Скачать CSV за период
        </button>
      ) : (
        <a href={exportCsvHref(csvBaseUrl, filter)}>Скачать CSV за период</a>
      )}
    </section>
  );
}
