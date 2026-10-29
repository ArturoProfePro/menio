import { afterEach, describe, expect, it, vi } from "vitest";

import {
  DEFAULT_TOKENS,
  parseTheme,
  THEME_PRESETS,
  themeToCss,
  tokensToCssVariables,
} from "./index";

afterEach(() => {
  vi.restoreAllMocks();
});

describe("parseTheme", () => {
  it("принимает известные токены и оставляет дефолты для отсутствующих", () => {
    const theme = parseTheme({
      name: "custom",
      tokens: { "color.bg": "#000000", density: "compact" },
    });

    expect(theme.name).toBe("custom");
    expect(theme.tokens["color.bg"]).toBe("#000000");
    expect(theme.tokens.density).toBe("compact");
    expect(theme.tokens["font.body"]).toBe(DEFAULT_TOKENS["font.body"]);
  });

  it("игнорирует неизвестные ключи и пишет их в лог", () => {
    const warn = vi.spyOn(console, "warn").mockImplementation(() => {});
    const theme = parseTheme({
      name: "custom",
      tokens: { "color.bg": "#000000", "evil.token": "x" },
      extra: true,
    });

    expect(warn).toHaveBeenCalledWith(expect.stringContaining("evil.token"));
    expect(warn).toHaveBeenCalledWith(expect.stringContaining("extra"));
    expect("evil.token" in theme.tokens).toBe(false);
  });

  it("невалидное значение заменяется дефолтом с логом", () => {
    const warn = vi.spyOn(console, "warn").mockImplementation(() => {});
    const theme = parseTheme({
      name: "custom",
      tokens: { "color.bg": "url(javascript:alert(1))", density: "huge" },
    });

    expect(warn).toHaveBeenCalledWith(expect.stringContaining("color.bg"));
    expect(theme.tokens["color.bg"]).toBe(DEFAULT_TOKENS["color.bg"]);
    expect(theme.tokens.density).toBe(DEFAULT_TOKENS.density);
  });

  it("невалидное имя темы заменяется fallback", () => {
    vi.spyOn(console, "warn").mockImplementation(() => {});
    const theme = parseTheme({ name: "bad name!", tokens: {} }, "paper");
    expect(theme.name).toBe("paper");
  });

  it("не-объект даёт дефолтную тему", () => {
    vi.spyOn(console, "warn").mockImplementation(() => {});
    const theme = parseTheme(null, "paper");
    expect(theme.name).toBe("paper");
    expect(theme.tokens).toEqual(DEFAULT_TOKENS);
  });
});

describe("themeToCss", () => {
  it("строит CSS-переменные под data-theme", () => {
    const theme = THEME_PRESETS["aurum"]!;
    const css = themeToCss(theme);

    expect(css).toContain(':root[data-theme="aurum"]');
    expect(css).toContain("--color-bg: #0f0e0c;");
    expect(css).toContain('--font-display: "Cormorant Garamond";');
    expect(css).toContain("--radius-card: 18px;");
  });

  it("возвращает все 8 переменных", () => {
    const variables = tokensToCssVariables(DEFAULT_TOKENS);
    expect(Object.keys(variables)).toHaveLength(8);
    expect(variables["--density"]).toBe("comfortable");
  });
});

describe("presets", () => {
  it("содержит 10 валидных референсных тем", () => {
    const presets = Object.values(THEME_PRESETS);
    expect(presets).toHaveLength(10);

    for (const preset of presets) {
      const parsed = parseTheme(preset, preset.name);
      expect(parsed.tokens).toEqual(preset.tokens);
      expect(parsed.name).toBe(preset.name);
    }
  });
});
