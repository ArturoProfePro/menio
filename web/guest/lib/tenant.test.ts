import { describe, expect, it } from "vitest";

import {
  createTenantDirectory,
  resolveTenant,
  resolveTenantSlug,
  TenantNotFoundError,
} from "./tenant";

const directory = createTenantDirectory("");

describe("resolveTenantSlug", () => {
  it("выделяет slug из поддомена", () => {
    expect(resolveTenantSlug("arabica.menio.kz")).toBe("arabica");
  });

  it("игнорирует порт и регистр", () => {
    expect(resolveTenantSlug("Arabica.Menio.KZ:3000")).toBe("arabica");
  });

  it("не пропускает корневой домен, вложенные поддомены и чужие хосты", () => {
    expect(resolveTenantSlug("menio.kz")).toBeNull();
    expect(resolveTenantSlug("a.b.menio.kz")).toBeNull();
    expect(resolveTenantSlug("example.com")).toBeNull();
    expect(resolveTenantSlug("bad_slug.menio.kz")).toBeNull();
    expect(resolveTenantSlug("")).toBeNull();
  });
});

describe("resolveTenant", () => {
  it("находит тенанта по host", async () => {
    const tenant = await resolveTenant({ host: "arabica.menio.kz:3000" }, directory);
    expect(tenant.slug).toBe("arabica");
    expect(tenant.name).toBe("Arabica");
  });

  it("находит тенанта по slug", async () => {
    const tenant = await resolveTenant({ slug: "PLOV" }, directory);
    expect(tenant.slug).toBe("plov");
  });

  it("неизвестный slug — TenantNotFoundError", async () => {
    await expect(resolveTenant({ slug: "missing" }, directory)).rejects.toBeInstanceOf(
      TenantNotFoundError,
    );
  });

  it("корневой host — TenantNotFoundError", async () => {
    await expect(resolveTenant({ host: "menio.kz" }, directory)).rejects.toBeInstanceOf(
      TenantNotFoundError,
    );
  });
});
