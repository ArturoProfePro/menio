import { describe, expect, it } from "vitest";

import { isCanary } from "./canary";

describe("isCanary", () => {
  it("детерминирована для одного tenant_id", () => {
    expect(isCanary("tenant-1")).toBe(isCanary("tenant-1"));
  });

  it("около 5% из 1000 тенантов", () => {
    const count = Array.from({ length: 1000 }, (_, index) =>
      isCanary(`tenant-${index}`),
    ).filter(Boolean).length;

    expect(count).toBeGreaterThan(30);
    expect(count).toBeLessThan(70);
  });

  it("0% и 100% — крайние случаи", () => {
    expect(isCanary("tenant-1", 0)).toBe(false);
    expect(isCanary("tenant-1", 100)).toBe(true);
  });
});
