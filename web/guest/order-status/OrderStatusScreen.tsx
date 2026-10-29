"use client";

import { screenForStatus, type OrderActionId } from "./states";

export type OrderStatusScreenProps = {
  status: string;
  orderId?: string;
  onRetry?: () => void;
  onCallWaiter?: () => void;
  onBackToMenu?: () => void;
};

export function OrderStatusScreen({
  status,
  orderId,
  onRetry,
  onCallWaiter,
  onBackToMenu,
}: OrderStatusScreenProps) {
  const screen = screenForStatus(status);
  const handlers: Record<OrderActionId, (() => void) | undefined> = {
    retry: onRetry,
    call_waiter: onCallWaiter,
    back_to_menu: onBackToMenu,
  };

  return (
    <section data-screen={screen.kind} role="status" aria-live="polite">
      <h1>{screen.title}</h1>
      <p>{screen.description}</p>
      {orderId ? <p>Заказ {orderId}</p> : null}

      <div>
        {screen.actions.map((action) => (
          <button key={action.id} type="button" onClick={handlers[action.id]}>
            {action.label}
          </button>
        ))}
      </div>
    </section>
  );
}
