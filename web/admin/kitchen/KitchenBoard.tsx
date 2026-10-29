"use client";

import { useEffect, useReducer } from "react";

import {
  applyKitchenEvent,
  initialKitchenState,
  kitchenOrders,
  parseKitchenEvent,
  setConnection,
  type ConnectionState,
  type KitchenEvent,
  type KitchenState,
} from "./events";

export type KitchenApi = {
  updateStatus(orderId: string, status: "accepted" | "cancelled"): Promise<void>;
};

type Action =
  | { type: "event"; event: KitchenEvent }
  | { type: "connection"; value: ConnectionState };

function reducer(state: KitchenState, action: Action): KitchenState {
  switch (action.type) {
    case "event":
      return applyKitchenEvent(state, action.event);
    case "connection":
      return setConnection(state, action.value);
  }
}

function defaultEventSourceFactory(url: string): EventSource {
  return new EventSource(url);
}

function connectionLabel(connection: ConnectionState): string {
  if (connection === "open") return "На связи";
  if (connection === "reconnecting") return "Переподключение…";
  return "Подключение…";
}

export function KitchenBoard({
  api,
  eventsUrl,
  eventSourceFactory = defaultEventSourceFactory,
}: {
  api: KitchenApi;
  eventsUrl: string;
  eventSourceFactory?: (url: string) => EventSource;
}) {
  const [state, dispatch] = useReducer(reducer, initialKitchenState);
  const orders = kitchenOrders(state);

  useEffect(() => {
    const source = eventSourceFactory(eventsUrl);

    const onOpen = () => dispatch({ type: "connection", value: "open" });
    const onError = () => dispatch({ type: "connection", value: "reconnecting" });
    const onMessage = (event: MessageEvent) => {
      const parsed = parseKitchenEvent(String(event.data));
      if (parsed) dispatch({ type: "event", event: parsed });
    };

    source.addEventListener("open", onOpen);
    source.addEventListener("error", onError);
    source.addEventListener("message", onMessage);

    return () => {
      source.removeEventListener("open", onOpen);
      source.removeEventListener("error", onError);
      source.removeEventListener("message", onMessage);
      source.close();
    };
  }, [eventsUrl, eventSourceFactory]);

  return (
    <section data-connection={state.connection} aria-live="polite">
      <h1>Кухня</h1>
      <p>{connectionLabel(state.connection)}</p>

      {orders.length === 0 ? (
        <p>Нет новых заказов</p>
      ) : (
        <ul>
          {orders.map((order) => (
            <li key={order.id} data-order-id={order.id} data-order-status={order.status}>
              <h2>Заказ {order.id}</h2>
              <p>Статус: {order.status}</p>
              <button type="button" onClick={() => void api.updateStatus(order.id, "accepted")}>
                Принять
              </button>
              <button type="button" onClick={() => void api.updateStatus(order.id, "cancelled")}>
                Отклонить
              </button>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
