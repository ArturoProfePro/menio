"use client";

import { useEffect, useState } from "react";

import { Alert, LoadingState } from "../../components/Feedback";
import { exportOrdersApi, listOrdersApi } from "../../lib/api";
import { currentMonthRange } from "../../lib/dates";
import { useSession } from "../../lib/useSession";
import { OrderHistoryTable } from "../../orders";
import type { OrderFilter, OrderRow } from "../../orders/orders";

export default function OrdersPage() {
  const session = useSession();
  const [rows, setRows] = useState<OrderRow[]>([]);
  const [error, setError] = useState<string | null>(null);
  const range = currentMonthRange();
  const filter: OrderFilter = { ...range, status: "", table: "" };

  useEffect(() => {
    if (!session) return;
    let active = true;
    const period = currentMonthRange();
    listOrdersApi(session.accessToken, { ...period, status: "", table: "" })
      .then((next) => active && setRows(next))
      .catch(() => active && setError("Не удалось загрузить историю."));
    return () => {
      active = false;
    };
  }, [session]);

  async function exportCsv(value: OrderFilter) {
    if (!session) return;
    const blob = await exportOrdersApi(session.accessToken, value);
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = "orders.csv";
    link.click();
    URL.revokeObjectURL(url);
  }

  if (!session) return <LoadingState label="Загружаем заказы…" />;
  return (
    <>
      {error ? <Alert>{error}</Alert> : null}
      <OrderHistoryTable
        rows={rows}
        initialFilter={filter}
        onExport={(value) => void exportCsv(value)}
      />
    </>
  );
}
