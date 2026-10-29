import { describe, expect, it } from "vitest";

import { formatMoney, validateAnalyticsFilter } from "./analytics";

describe("analytics", () => {
  it("форматирует деньги и валидирует даты", () => {
    expect(formatMoney("300.00")).toBe("300.00 KZT");
    expect(validateAnalyticsFilter({ dateFrom: "2026-10-01", dateTo: "2026-10-31" })).toEqual([]);
    expect(validateAnalyticsFilter({ dateFrom: "2026-11-01", dateTo: "2026-10-31" })).toHaveLength(1);
    expect(validateAnalyticsFilter({ dateFrom: "bad", dateTo: "2026-10-31" })).toHaveLength(1);
  });
});
