export type KitchenOrder = {
  id: string;
  status: string;
  clientOrderId?: string;
  posOrderId?: string;
  updatedSeq: number;
};

export type KitchenEvent = {
  seq: number;
  type: string;
  order_id: string;
  status: string;
  payload?: Record<string, unknown>;
};

export type ConnectionState = "connecting" | "open" | "reconnecting";

export type KitchenState = {
  orders: Record<string, KitchenOrder>;
  lastEventId: number;
  connection: ConnectionState;
};

export const initialKitchenState: KitchenState = {
  orders: {},
  lastEventId: 0,
  connection: "connecting",
};

function optionalString(value: unknown): string | undefined {
  return typeof value === "string" && value.length > 0 ? value : undefined;
}

export function parseKitchenEvent(raw: string): KitchenEvent | null {
  try {
    const parsed: unknown = JSON.parse(raw);
    if (typeof parsed !== "object" || parsed === null || Array.isArray(parsed)) return null;
    const record = parsed as Record<string, unknown>;

    if (
      typeof record.seq !== "number" ||
      typeof record.order_id !== "string" ||
      typeof record.status !== "string"
    ) {
      return null;
    }

    return {
      seq: record.seq,
      type: typeof record.type === "string" ? record.type : "order.status",
      order_id: record.order_id,
      status: record.status,
      payload:
        typeof record.payload === "object" && record.payload !== null
          ? (record.payload as Record<string, unknown>)
          : undefined,
    };
  } catch {
    return null;
  }
}

export function applyKitchenEvent(state: KitchenState, event: KitchenEvent): KitchenState {
  if (event.seq <= state.lastEventId) return state;

  const existing = state.orders[event.order_id];
  const order: KitchenOrder = {
    id: event.order_id,
    status: event.status,
    clientOrderId:
      optionalString(event.payload?.client_order_id) ?? existing?.clientOrderId,
    posOrderId: optionalString(event.payload?.pos_order_id) ?? existing?.posOrderId,
    updatedSeq: event.seq,
  };

  return {
    ...state,
    lastEventId: event.seq,
    orders: { ...state.orders, [event.order_id]: order },
  };
}

export function setConnection(state: KitchenState, connection: ConnectionState): KitchenState {
  return { ...state, connection };
}

export function kitchenOrders(state: KitchenState): KitchenOrder[] {
  return Object.values(state.orders)
    .filter((order) => order.status !== "cancelled" && order.status !== "completed")
    .sort((a, b) => b.updatedSeq - a.updatedSeq);
}
