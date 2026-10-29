import { describe, expect, it } from "vitest";

import { canRollback, parseDraftText, type ThemeVersion } from "./theme";

const published: ThemeVersion = {
  id: "1",
  version: 1,
  status: "published",
  tokens: {},
  blocks: {},
  createdAt: "2026-10-01T00:00:00+00:00",
};

describe("theme editor", () => {
  it("парсит валидный JSON-драфт", () => {
    const parsed = parseDraftText(
      JSON.stringify({
        tokens: { "color.bg": "#000000" },
        blocks: { sections: ["hero"] },
      }),
    );

    expect(parsed.ok).toBe(true);
  });

  it("объясняет невалидный JSON и пустые tokens", () => {
    expect(parseDraftText("{bad")).toEqual({ ok: false, error: "Невалидный JSON." });
    expect(parseDraftText(JSON.stringify({ tokens: {}, blocks: {} })).ok).toBe(false);
  });

  it("откат доступен только при наличии архива", () => {
    expect(canRollback([published])).toBe(false);
    expect(canRollback([published, { ...published, version: 2, status: "archived" }])).toBe(true);
  });
});
