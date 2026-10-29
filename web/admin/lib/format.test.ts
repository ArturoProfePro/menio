import { describe, expect, it } from "vitest";

import { monthLabel, prettyTenant, shortId } from "./format";

describe("format", () => {
  it("делает имя тенанта читаемым", () => {
    expect(prettyTenant("aurum")).toBe("Aurum");
    expect(prettyTenant()).toBe("Ресторан");
  });

  it("сокращает длинные идентификаторы", () => {
    expect(shortId("88d96775-1d03-4ac4-91a5-cdf1f59583af")).toBe("88d96775");
    expect(shortId("short")).toBe("short");
  });

  it("подписывает месяц без сокращения «г.»", () => {
    expect(monthLabel(new Date(2026, 9, 15))).toBe("октябрь 2026");
  });
});
