/**
 * Состояние заказа -> экран гостя.
 *
 * У каждого экрана есть действие: повторить, позвать официанта или вернуться
 * в меню. Неизвестный статус не оставляет пустой экран, а показывает общий
 * экран ошибки с повтором.
 */

export type OrderScreenKind = "success" | "error" | "stop_list" | "pos_unavailable";
export type OrderActionId = "retry" | "call_waiter" | "back_to_menu";

export type OrderAction = {
  id: OrderActionId;
  label: string;
};

export type OrderScreen = {
  kind: OrderScreenKind;
  title: string;
  description: string;
  actions: OrderAction[];
};

const SCREENS: Record<OrderScreenKind, OrderScreen> = {
  success: {
    kind: "success",
    title: "Заказ принят",
    description: "Кухня получила заказ. Статус обновится автоматически.",
    actions: [
      { id: "call_waiter", label: "Позвать официанта" },
      { id: "back_to_menu", label: "Вернуться в меню" },
    ],
  },
  error: {
    kind: "error",
    title: "Не удалось оформить заказ",
    description: "Проверьте соединение и попробуйте ещё раз. Заказ не потерян.",
    actions: [
      { id: "retry", label: "Повторить" },
      { id: "call_waiter", label: "Позвать официанта" },
    ],
  },
  stop_list: {
    kind: "stop_list",
    title: "Позиция недоступна",
    description: "Одна из позиций закончилась. Вернитесь в меню и выберите другую.",
    actions: [
      { id: "back_to_menu", label: "Вернуться в меню" },
      { id: "call_waiter", label: "Позвать официанта" },
    ],
  },
  pos_unavailable: {
    kind: "pos_unavailable",
    title: "Кухня временно недоступна",
    description: "Заказ сохранён. Мы отправим его на кухню, как только связь восстановится.",
    actions: [
      { id: "retry", label: "Повторить отправку" },
      { id: "call_waiter", label: "Позвать официанта" },
    ],
  },
};

const SUCCESS_STATUSES = new Set(["created", "accepted", "cooking", "ready", "completed"]);

export function screenForStatus(status: string): OrderScreen {
  if (SUCCESS_STATUSES.has(status)) return SCREENS.success;
  if (status === "stop_list") return SCREENS.stop_list;
  if (status === "pos_unavailable") return SCREENS.pos_unavailable;
  return SCREENS.error;
}
