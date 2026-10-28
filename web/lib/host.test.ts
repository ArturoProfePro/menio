import { describe, expect, it } from "vitest";

import { resolveTenantSlug } from "./host";

describe("resolveTenantSlug", () => {
  it("выделяет slug из поддомена", () => {
    expect(resolveTenantSlug("arabica.menio.kz")).toBe("arabica");
  });

  it("игнорирует порт и регистр", () => {
    expect(resolveTenantSlug("Arabica.Menio.KZ:3000")).toBe("arabica");
  });

  it("возвращает null для корневого домена и чужих хостов", () => {
    expect(resolveTenantSlug("menio.kz")).toBeNull();
    expect(resolveTenantSlug("example.com")).toBeNull();
    expect(resolveTenantSlug("")).toBeNull();
  });

  it("не пропускает вложенные поддомены и недопустимые символы", () => {
    expect(resolveTenantSlug("a.b.menio.kz")).toBeNull();
    expect(resolveTenantSlug("bad_slug.menio.kz")).toBeNull();
    expect(resolveTenantSlug("-x.menio.kz")).toBeNull();
  });
});
