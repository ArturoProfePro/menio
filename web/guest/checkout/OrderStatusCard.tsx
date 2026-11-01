import styles from "../app/order/order.module.css";
import { orderNumber, orderStatusLabel, type OrderView } from "./order";

export function OrderStatusCard({ order }: { order: OrderView }) {
  return (
    <section data-order-status={order.status} aria-live="polite">
      <h1 title={order.id}>Заказ {orderNumber(order.id)}</h1>
      {order.customer_name ? (
        <p className={styles.customer}>{order.customer_name}</p>
      ) : null}
      <p>{orderStatusLabel(order.status)}</p>
      <p>
        {order.total} {order.currency}
      </p>
      {order.pos_order_id ? <p>Номер на кухне: {order.pos_order_id}</p> : null}
    </section>
  );
}
