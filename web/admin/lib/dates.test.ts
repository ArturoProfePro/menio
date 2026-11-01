import { describe, expect, it } from "vitest";

import { currentMonthRange, todayRange } from "./dates";

describe("currentMonthRange", () => {
  it("возвращает весь текущий месяц", () => {
    expect(currentMonthRange(new Date(2026, 9, 15))).toEqual({
      dateFrom: "2026-10-01",
      dateTo: "2026-10-31",
    });
  });

  it("учитывает февраль високосного года", () => {
    expect(currentMonthRange(new Date(2024, 1, 10))).toEqual({
      dateFrom: "2024-02-01",
      dateTo: "2024-02-29",
    });
  });

  it("закрывает декабрь 31-м числом", () => {
    expect(currentMonthRange(new Date(2026, 11, 1))).toEqual({
      dateFrom: "2026-12-01",
      dateTo: "2026-12-31",
    });
  });
});

describe("todayRange", () => {
  it("возвращает один день", () => {
    expect(todayRange(new Date(2026, 10, 1, 18, 30))).toEqual({
      dateFrom: "2026-11-01",
      dateTo: "2026-11-01",
    });
  });
});
