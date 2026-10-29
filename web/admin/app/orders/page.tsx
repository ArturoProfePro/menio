"use client";

import { useEffect, useState } from "react";

import { exportOrdersApi, listOrdersApi } from "../../lib/api";
import { useSession } from "../../lib/useSession";
import { OrderHistoryTable } from "../../orders";
import type { OrderFilter, OrderRow } from "../../orders/orders";

const FILTER: OrderFilter = {
  dateFrom: "2026-10-01",
  dateTo: "2026-10-31",
  status: "",
  table: "",
};

export default function OrdersPage() {
  const session = useSession();
  const [rows, setRows] = useState<OrderRow[]>([]);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!session) return;
    let active = true;
    listOrdersApi(session.accessToken, FILTER)
      .then((next) => active && setRows(next))
      .catch(() => active && setError("Не удалось загрузить историю."));
    return () => {
      active = false;
    };
  }, [session]);

  async function exportCsv(filter: OrderFilter) {
    if (!session) return;
    const blob = await exportOrdersApi(session.accessToken, filter);
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = "orders.csv";
    link.click();
    URL.revokeObjectURL(url);
  }

  if (!session) return <p>Загрузка…</p>;
  return (
    <>
      {error ? <p role="alert">{error}</p> : null}
      <OrderHistoryTable rows={rows} onExport={(filter) => void exportCsv(filter)} />
    </>
  );
}
