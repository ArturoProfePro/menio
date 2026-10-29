import { describe, expect, it } from "vitest";

import { formatMinor, parseMoneyToMinor } from "./money";

describe("cart money", () => {
  it("парсит и форматирует без float", () => {
    expect(parseMoneyToMinor("2900.00")).toBe(290000);
    expect(parseMoneyToMinor("0.5")).toBe(50);
    expect(formatMinor(290050, "KZT")).toBe("2900.50 KZT");
  });

  it("отклоняет мусор", () => {
    expect(() => parseMoneyToMinor("1.234")).toThrow();
    expect(() => parseMoneyToMinor("-1")).toThrow();
    expect(() => formatMinor(1.5, "KZT")).toThrow();
  });
});
