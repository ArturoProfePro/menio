import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";

import { THEME_PRESETS } from "../../packages/ui/tokens";
import { ThemeStyle } from "./ThemeStyle";

describe("ThemeStyle", () => {
  it("отдаёт CSS-переменные серверным <style> без клиентского JS", () => {
    const theme = THEME_PRESETS["aurum"]!;
    const html = renderToStaticMarkup(createElement(ThemeStyle, { theme }));

    expect(html).toContain("<style>");
    expect(html).toContain(':root[data-theme="aurum"]');
    expect(html).toContain("--color-bg: #0f0e0c;");
    expect(html).toContain("background: var(--color-bg)");
    expect(html).toContain('[data-density="compact"]');
    expect(html).not.toContain("<script");
  });
});
