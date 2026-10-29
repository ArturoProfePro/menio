import { describe, expect, it } from "vitest";

import { slugFromHost, slugFromPath, slugFromQuery } from "./tenantSlug";

describe("slugFromPath", () => {
  it("берёт тенанта из обычного маршрута", () => {
    expect(slugFromPath("/aurum")).toBe("aurum");
  });

  it("берёт тенанта из QR-маршрута /v/{venue}/{table}", () => {
    expect(slugFromPath("/v/aurum/7")).toBe("aurum");
    expect(slugFromPath("/v/aurum/20")).toBe("aurum");
  });

  it("не принимает неверный slug", () => {
    expect(slugFromPath("/v/bad_slug/7")).toBeNull();
    expect(slugFromPath("/v/")).toBeNull();
    expect(slugFromPath("/")).toBeNull();
  });
});

describe("slugFromQuery", () => {
  it("берёт тенанта для checkout и order", () => {
    expect(slugFromQuery("/checkout", new URLSearchParams("tenant=aurum"))).toBe("aurum");
    expect(slugFromQuery("/order/abc", new URLSearchParams("tenant=aurum"))).toBe("aurum");
  });

  it("игнорирует query на остальных страницах", () => {
    expect(slugFromQuery("/aurum", new URLSearchParams("tenant=other"))).toBeNull();
    expect(slugFromQuery("/checkout", new URLSearchParams("tenant=bad_slug"))).toBeNull();
  });
});

describe("slugFromHost", () => {
  it("достаёт тенанта из поддомена", () => {
    expect(slugFromHost("aurum.menio.kz")).toBe("aurum");
    expect(slugFromHost("aurum.menio.kz:443")).toBe("aurum");
  });

  it("не трогает основной домен и чужие хосты", () => {
    expect(slugFromHost("menio.kz")).toBeNull();
    expect(slugFromHost("a.b.menio.kz")).toBeNull();
    expect(slugFromHost("example.com")).toBeNull();
  });
});
