import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";

import { GuestMenu } from "./GuestMenu";

describe("GuestMenu", () => {
  it("рендерит меню на сервере без клиентского JS", () => {
    const html = renderToStaticMarkup(
      createElement(GuestMenu, {
        tenant: { id: "demo-arabica", slug: "arabica", name: "Arabica", currency: "KZT" },
        menu: {
          categories: ["Салаты"],
          items: [
            {
              posId: "p-1",
              name: "Цезарь",
              description: "Романо, курица, пармезан",
              price: "2900.00",
              currency: "KZT",
            },
          ],
        },
      }),
    );

    expect(html).toContain("Arabica");
    expect(html).toContain("Цезарь");
    expect(html).toContain("2900.00 KZT");
    expect(html).not.toContain("<script");
  });

  it("показывает пустое состояние", () => {
    const html = renderToStaticMarkup(
      createElement(GuestMenu, {
        tenant: { id: "demo-plov", slug: "plov", name: "Плов House", currency: "KZT" },
        menu: { categories: [], items: [] },
      }),
    );

    expect(html).toContain("Меню пока пустое");
  });
});
