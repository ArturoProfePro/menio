export type CheckoutLineInput = {
  posId: string;
  quantity: number;
  modifierOptionIds?: string[];
};

export type CheckoutInput = {
  venueId: string;
  tableLabel?: string;
  customerName?: string;
  lines: CheckoutLineInput[];
};

export type OrderPayloadLine = {
  pos_id: string;
  quantity: number;
  modifier_option_ids: string[];
};

export type CreateOrderPayload = {
  client_order_id: string;
  venue_id: string;
  table_label?: string;
  customer_name?: string;
  cart: {
    lines: OrderPayloadLine[];
  };
};

export type OrderLine = {
  menu_item_id: string;
  pos_id: string;
  name: string;
  quantity: number;
  unit_price: string;
  line_total: string;
  currency: string;
};

export type OrderView = {
  id: string;
  client_order_id: string;
  status: string;
  total: string;
  currency: string;
  pos_order_id?: string | null;
  table_label?: string | null;
  customer_name?: string | null;
  created_at: string;
  lines?: OrderLine[];
};

export interface OrderApi {
  createOrder(payload: CreateOrderPayload, signal?: AbortSignal): Promise<OrderView>;
  getOrder(orderId: string, signal?: AbortSignal): Promise<OrderView>;
}

const STATUS_LABELS: Record<string, string> = {
  created: "Заказ создан",
  accepted: "Заказ принят",
  cooking: "Готовится",
  ready: "Готов",
  completed: "Выполнен",
  cancelled: "Отменён",
  pos_unavailable: "Кухня временно недоступна, заказ сохранён",
  pos_error: "Ошибка отправки на кухню",
};

export function orderStatusLabel(status: string): string {
  return STATUS_LABELS[status] ?? "Статус обновляется";
}

/** Короткий номер для экрана гостя; короткие тестовые id не трогаем. */
export function orderNumber(id: string): string {
  return id.length > 12 ? id.slice(0, 6).toUpperCase() : id;
}

/** Имя обязательно: по нему кухня и экран готовности называют заказ. */
export function validateCustomerName(name: string): string | null {
  return name.trim().length < 2 ? "Напишите имя — его увидят на кухне." : null;
}

export function buildOrderPayload(
  input: CheckoutInput,
  clientOrderId: string,
): CreateOrderPayload {
  if (!clientOrderId.trim()) throw new Error("client_order_id не может быть пустым");
  if (!input.venueId.trim()) throw new Error("venue_id не может быть пустым");
  if (input.lines.length === 0) throw new Error("корзина пуста");
  const customerName = input.customerName?.trim();
  if (customerName !== undefined && customerName.length > 0 && customerName.length < 2) {
    throw new Error("имя короче двух символов");
  }

  return {
    client_order_id: clientOrderId,
    venue_id: input.venueId,
    ...(input.tableLabel ? { table_label: input.tableLabel } : {}),
    ...(customerName ? { customer_name: customerName } : {}),
    cart: {
      lines: input.lines.map((line) => {
        if (!Number.isInteger(line.quantity) || line.quantity < 1 || line.quantity > 99) {
          throw new Error("количество должно быть целым от 1 до 99");
        }
        return {
          pos_id: line.posId,
          quantity: line.quantity,
          modifier_option_ids: line.modifierOptionIds ?? [],
        };
      }),
    },
  };
}
