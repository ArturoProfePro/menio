import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it, vi } from "vitest";

import { OnboardingWizard } from "./OnboardingWizard";
import type { OnboardingApi } from "./onboarding";

const api: OnboardingApi = {
  connect: vi.fn(async () => ({
    provider: "poster",
    status: "connected",
    categories: 4,
    items: 40,
    message: "POS подключён, меню импортировано",
  })),
};

describe("OnboardingWizard", () => {
  it("показывает шаг ввода ключа, не раскрывая секрет", () => {
    const html = renderToStaticMarkup(createElement(OnboardingWizard, { api }));

    expect(html).toContain('data-onboarding-step="form"');
    expect(html).toContain("Подключение POS");
    expect(html).toContain('type="password"');
    expect(html).toContain("Проверить и импортировать");
    expect(html).toContain("Poster");
    expect(html).toContain("iiko");
    expect(html).not.toContain("super-secret");
  });
});
