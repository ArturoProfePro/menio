export type OrderRow = {
  id: string;
  clientOrderId: string;
  status: string;
  total: string;
  currency: string;
  tableLabel?: string | null;
  customerName?: string | null;
  createdAt: string;
  itemsCount: number;
};

export type OrderFilter = {
  dateFrom: string;
  dateTo: string;
  status: string;
  table: string;
};

const DATE = /^\d{4}-\d{2}-\d{2}$/;

export function validateOrderFilter(filter: OrderFilter): string[] {
  const errors: string[] = [];
  if (!DATE.test(filter.dateFrom) || !DATE.test(filter.dateTo)) {
    errors.push("Даты — в формате YYYY-MM-DD.");
  } else if (filter.dateFrom > filter.dateTo) {
    errors.push("Дата начала позже даты конца.");
  }
  return errors;
}

export function filterOrders(rows: OrderRow[], filter: OrderFilter): OrderRow[] {
  return rows.filter((row) => {
    const day = row.createdAt.slice(0, 10);
    if (day < filter.dateFrom || day > filter.dateTo) return false;
    if (filter.status && row.status !== filter.status) return false;
    if (filter.table && row.tableLabel !== filter.table) return false;
    return true;
  });
}

export function exportCsvHref(baseUrl: string, filter: OrderFilter): string {
  const params = new URLSearchParams({
    date_from: filter.dateFrom,
    date_to: filter.dateTo,
  });
  if (filter.status) params.set("status", filter.status);
  if (filter.table) params.set("table_label", filter.table);
  return `${baseUrl}?${params.toString()}`;
}
