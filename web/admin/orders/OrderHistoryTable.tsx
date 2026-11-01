"use client";

import { useMemo, useState } from "react";

import { Alert, EmptyState } from "../components/Feedback";
import { PageHeader } from "../components/PageHeader";
import { StatusBadge } from "../components/StatusBadge";
import { formatDateTime, shortId } from "../lib/format";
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
  initialFilter,
  onExport,
}: {
  rows: OrderRow[];
  csvBaseUrl?: string;
  initialFilter?: OrderFilter;
  onExport?: (filter: OrderFilter) => void;
}) {
  const [filter, setFilter] = useState<OrderFilter>(initialFilter ?? DEFAULT_FILTER);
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
      <PageHeader
        eyebrow="Операции"
        title="История заказов"
        description="Заказы со столов, статусы POS и выгрузка за период."
        actions={
          onExport ? (
            <button className="btn btn-primary" type="button" onClick={() => onExport(filter)}>
              Скачать CSV за период
            </button>
          ) : (
            <a className="btn btn-primary" href={exportCsvHref(csvBaseUrl, filter)}>
              Скачать CSV за период
            </a>
          )
        }
      />

      <div className="card filter-card">
        <div className="card-body">
          <div className="filter-grid">
            <label className="field">
              <span>С</span>
              <input
                type="date"
                value={filter.dateFrom}
                onChange={(event) => change("dateFrom", event.target.value)}
              />
            </label>
            <label className="field">
              <span>По</span>
              <input
                type="date"
                value={filter.dateTo}
                onChange={(event) => change("dateTo", event.target.value)}
              />
            </label>
            <label className="field">
              <span>Статус</span>
              <select
                value={filter.status}
                onChange={(event) => change("status", event.target.value)}
              >
                <option value="">Все</option>
                <option value="created">Новый</option>
                <option value="accepted">Готовится</option>
                <option value="ready">Готов к выдаче</option>
                <option value="completed">Выдан</option>
                <option value="cancelled">Отменён</option>
                <option value="pos_unavailable">POS недоступен</option>
              </select>
            </label>
            <label className="field">
              <span>Стол</span>
              <input
                value={filter.table}
                onChange={(event) => change("table", event.target.value)}
                placeholder="например, 7"
              />
            </label>
            <div className="filter-actions">
              <span className="badge badge-neutral">
                Найдено: <strong>{visible.length}</strong>
              </span>
            </div>
          </div>

          {errors.length > 0 ? (
            <Alert className="alert-inline">
              <ul>
                {errors.map((error) => (
                  <li key={error}>{error}</li>
                ))}
              </ul>
            </Alert>
          ) : null}
        </div>
      </div>

      <div className="card">
        {visible.length === 0 ? (
          <EmptyState
            title="Заказов за период нет"
            hint="Измените фильтр или оформите заказ через QR-меню."
          />
        ) : (
          <div className="table-wrap">
            <table className="data-table orders-table">
              <thead>
                <tr>
                  <th>Заказ</th>
                  <th>Дата</th>
                  <th>Стол</th>
                  <th>Гость</th>
                  <th>Статус</th>
                  <th>Сумма</th>
                  <th>Позиций</th>
                </tr>
              </thead>
              <tbody>
                {visible.map((row) => (
                  <tr key={row.id} data-order-id={row.id}>
                    <td data-label="Заказ">
                      <span className="mono" title={row.id}>
                        #{shortId(row.id)}
                      </span>
                    </td>
                    <td data-label="Дата">{formatDateTime(row.createdAt)}</td>
                    <td data-label="Стол">{row.tableLabel ?? "—"}</td>
                    <td data-label="Гость">{row.customerName ?? "—"}</td>
                    <td data-label="Статус">
                      <StatusBadge status={row.status} />
                    </td>
                    <td className="money" data-label="Сумма">
                      {row.total} {row.currency}
                    </td>
                    <td data-label="Позиций">{row.itemsCount}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </section>
  );
}
