import { afterEach, describe, expect, it, vi } from "vitest";

import { createThemeDirectory, resolveThemeForTenant } from "./theme";

afterEach(() => {
  vi.restoreAllMocks();
});

describe("theme directory", () => {
  it("arabica получает aurum, plov — olive", async () => {
    const directory = createThemeDirectory("");

    expect((await resolveThemeForTenant("arabica", directory)).name).toBe("aurum");
    expect((await resolveThemeForTenant("plov", directory)).name).toBe("olive");
  });

  it("неизвестный тенант получает дефолтную тему, а не падает", async () => {
    const directory = createThemeDirectory("");
    expect((await resolveThemeForTenant("unknown", directory)).name).toBe("paper");
  });

  it("ENV-тема парсится, неизвестный токен игнорируется с логом", async () => {
    const warn = vi.spyOn(console, "warn").mockImplementation(() => {});
    const directory = createThemeDirectory(
      JSON.stringify({
        custom: {
          name: "custom",
          tokens: { "color.bg": "#123456", "unknown.token": "x" },
        },
      }),
    );

    const theme = await resolveThemeForTenant("custom", directory);
    expect(theme.tokens["color.bg"]).toBe("#123456");
    expect(warn).toHaveBeenCalledWith(expect.stringContaining("unknown.token"));
  });
});
