import { orderStatusLabel, type OrderView } from "./order";

export function OrderStatusCard({ order }: { order: OrderView }) {
  return (
    <section data-order-status={order.status} aria-live="polite">
      <h1>Заказ {order.id}</h1>
      <p>{orderStatusLabel(order.status)}</p>
      <p>
        {order.total} {order.currency}
      </p>
      {order.pos_order_id ? <p>Номер на кухне: {order.pos_order_id}</p> : null}
    </section>
  );
}
