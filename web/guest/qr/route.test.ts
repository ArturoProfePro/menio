import { describe, expect, it } from "vitest";

import { buildQrPath, parseQrRoute, QrRouteError } from "./route";

describe("parseQrRoute", () => {
  it("принимает slug/UUID и стол 1..99", () => {
    expect(parseQrRoute("Arabica", "7")).toEqual({ venue: "arabica", table: "7" });
    expect(parseQrRoute("a7000000-0000-4000-8000-000000000011", "20")).toEqual({
      venue: "a7000000-0000-4000-8000-000000000011",
      table: "20",
    });
  });

  it("отклоняет подмену table", () => {
    for (const table of ["0", "100", "abc", "1/2", "-1", "01"]) {
      expect(() => parseQrRoute("arabica", table)).toThrow(QrRouteError);
    }
  });

  it("отклоняет неверный venue", () => {
    for (const venue of ["", "bad_slug", "-x", "a.b", "x".repeat(100)]) {
      expect(() => parseQrRoute(venue, "7")).toThrow(QrRouteError);
    }
  });

  it("строит путь для QR", () => {
    expect(buildQrPath("arabica", "7")).toBe("/v/arabica/7");
  });
});
