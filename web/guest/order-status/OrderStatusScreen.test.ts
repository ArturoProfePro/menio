import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";

import { OrderStatusScreen } from "./OrderStatusScreen";

function render(status: string): string {
  return renderToStaticMarkup(
    createElement(OrderStatusScreen, { status, orderId: "order-42" }),
  );
}

describe("OrderStatusScreen", () => {
  it("успех: номер заказа и действия", () => {
    const html = render("accepted");

    expect(html).toContain('data-screen="success"');
    expect(html).toContain("Заказ принят");
    expect(html).toContain("Заказ order-42");
    expect(html).toContain("Позвать официанта");
    expect(html).toContain("Вернуться в меню");
    expect(html.match(/<button/g)).toHaveLength(2);
  });

  it("ошибка: повтор и вызов официанта", () => {
    const html = render("pos_error");

    expect(html).toContain('data-screen="error"');
    expect(html).toContain("Повторить");
    expect(html).toContain("Позвать официанта");
  });

  it("стоп-лист: возврат в меню", () => {
    const html = render("stop_list");

    expect(html).toContain('data-screen="stop_list"');
    expect(html).toContain("Позиция недоступна");
    expect(html).toContain("Вернуться в меню");
  });

  it("POS недоступен: заказ сохранён и можно повторить", () => {
    const html = render("pos_unavailable");

    expect(html).toContain('data-screen="pos_unavailable"');
    expect(html).toContain("Кухня временно недоступна");
    expect(html).toContain("Повторить отправку");
    expect(html).toContain("Позвать официанта");
  });
});
