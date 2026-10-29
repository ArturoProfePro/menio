import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";

import { AnalyticsCards } from "./AnalyticsCards";

describe("AnalyticsCards", () => {
  it("показывает заказы, выручку, средний чек и топ", () => {
    const html = renderToStaticMarkup(
      createElement(AnalyticsCards, {
        summary: {
          orders: 2,
          revenue: "300.00",
          averageCheck: "150.00",
          topItems: [{ name: "Плов", quantity: 3, revenue: "300.00" }],
        },
      }),
    );

    expect(html).toContain("Заказов");
    expect(html).toContain("300.00 KZT");
    expect(html).toContain("150.00 KZT");
    expect(html).toContain("Плов");
  });
});
