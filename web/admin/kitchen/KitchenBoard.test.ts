import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it, vi } from "vitest";

import { KitchenBoard, type KitchenApi } from "./KitchenBoard";

const api: KitchenApi = { updateStatus: vi.fn(async () => {}) };

describe("KitchenBoard", () => {
  it("на SSR показывает подключение и пустое состояние", () => {
    const html = renderToStaticMarkup(
      createElement(KitchenBoard, { api, eventsUrl: "/api/v1/kitchen/events" }),
    );

    expect(html).toContain('data-connection="connecting"');
    expect(html).toContain("Подключение…");
    expect(html).toContain("Нет новых заказов");
    expect(html).toContain('aria-live="polite"');
  });
});
