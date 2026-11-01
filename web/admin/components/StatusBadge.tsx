const STATUS: Record<string, { label: string; tone: string }> = {
  created: { label: "Новый", tone: "neutral" },
  accepted: { label: "Готовится", tone: "success" },
  cooking: { label: "Готовится", tone: "success" },
  ready: { label: "Готов к выдаче", tone: "success" },
  completed: { label: "Выдан", tone: "neutral" },
  cancelled: { label: "Отменён", tone: "danger" },
  pos_unavailable: { label: "POS недоступен", tone: "warn" },
  pos_error: { label: "Ошибка POS", tone: "danger" },
  pending: { label: "В обработке", tone: "neutral" },
  published: { label: "Опубликована", tone: "success" },
  draft: { label: "Черновик", tone: "neutral" },
  archived: { label: "Архив", tone: "neutral" },
};

export function StatusBadge({ status }: { status: string }) {
  const item = STATUS[status] ?? { label: status, tone: "neutral" };
  return (
    <span className={`badge badge-${item.tone}`} data-status={status}>
      <span className="badge-dot" />
      {item.label}
    </span>
  );
}
