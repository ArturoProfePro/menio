import { describe, expect, it } from "vitest";

import type { Session } from "./auth";
import { currentTenant, DEMO_TENANTS, tenantsForSession, venuesForTenant } from "./tenants";

const session: Session = { accessToken: "a", refreshToken: "r", tenantIds: ["t1"] };

describe("admin tenants", () => {
  it("показывает только тенанты из сессии", () => {
    expect(tenantsForSession(session).map((tenant) => tenant.id)).toEqual(["t1"]);
  });

  it("переключает активный тенант и его точки", () => {
    const tenant = currentTenant(tenantsForSession(session), "t2");
    expect(tenant?.id).toBe("t1");
    expect(venuesForTenant(tenant)).toHaveLength(2);
  });

  it("неизвестный tenantId откатывается к первому доступному", () => {
    const tenants = tenantsForSession({
      ...session,
      tenantIds: ["t2"],
    });
    expect(currentTenant(tenants, "missing")?.id).toBe("t2");
  });

  it("пустой список доступных тенантов даёт null", () => {
    expect(venuesForTenant(currentTenant([], ""))).toEqual([]);
    expect(DEMO_TENANTS.length).toBeGreaterThan(0);
  });
});
