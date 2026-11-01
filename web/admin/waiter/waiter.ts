import type { OrderRow } from "../orders/orders";

export type WaiterTab = "active" | "ready" | "done";

export type WaiterAction = {
  status: "accepted" | "ready" | "completed";
  label: string;
};

const ACTIVE = new Set(["created", "accepted", "pos_unavailable", "cooking"]);
const READY = new Set(["ready"]);
const DONE = new Set(["completed", "cancelled"]);

export function tabForStatus(status: string): WaiterTab {
  if (READY.has(status)) return "ready";
  if (DONE.has(status)) return "done";
  return "active";
}

export function filterForTab(rows: OrderRow[], tab: WaiterTab): OrderRow[] {
  const filtered = rows.filter((row) => tabForStatus(row.status) === tab);
  return filtered.sort((a, b) =>
    tab === "done"
      ? b.createdAt.localeCompare(a.createdAt)
      : a.createdAt.localeCompare(b.createdAt),
  );
}

export function statusLabel(status: string): string {
  const labels: Record<string, string> = {
    created: "Новый",
    accepted: "Готовится",
    cooking: "Готовится",
    pos_unavailable: "POS недоступен",
    pos_error: "Ошибка POS",
    ready: "Готов к выдаче",
    completed: "Выдан",
    cancelled: "Отменён",
  };
  return labels[status] ?? status;
}

export type StatusTone = "new" | "cooking" | "ready" | "done" | "danger" | "muted";

export function statusTone(status: string): StatusTone {
  if (status === "created") return "new";
  if (status === "ready") return "ready";
  if (status === "completed") return "done";
  if (status === "cancelled") return "danger";
  if (status === "pos_unavailable" || status === "pos_error") return "danger";
  return "cooking";
}

export function nextAction(status: string): WaiterAction | null {
  if (status === "created" || status === "pos_unavailable") {
    return { status: "accepted", label: "Взять в работу" };
  }
  if (status === "accepted" || status === "cooking") {
    return { status: "ready", label: "Готов к выдаче" };
  }
  if (status === "ready") {
    return { status: "completed", label: "Выдать гостю" };
  }
  return null;
}

export function backAction(status: string): WaiterAction | null {
  return status === "ready" ? { status: "accepted", label: "Вернуть в работу" } : null;
}

export function canCancel(status: string): boolean {
  return ACTIVE.has(status);
}

export function shortOrderId(id: string): string {
  return id.length > 6 ? id.slice(0, 6).toUpperCase() : id.toUpperCase();
}

export function ageLabel(createdAt: string, now = Date.now()): string {
  const created = new Date(createdAt).getTime();
  if (Number.isNaN(created)) return "—";
  const minutes = Math.max(0, Math.floor((now - created) / 60000));
  if (minutes < 1) return "только что";
  if (minutes < 60) return `${minutes} мин`;
  const hours = Math.floor(minutes / 60);
  const rest = minutes % 60;
  return rest === 0 ? `${hours} ч` : `${hours} ч ${rest} мин`;
}

export const WAITER_TABS: { id: WaiterTab; label: string }[] = [
  { id: "active", label: "В работе" },
  { id: "ready", label: "К выдаче" },
  { id: "done", label: "Выдано" },
];
