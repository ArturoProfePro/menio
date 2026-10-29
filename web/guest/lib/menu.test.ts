import { describe, expect, it } from "vitest";

import { createMenuSource } from "./menu";
import { createTenantDirectory, resolveTenant } from "./tenant";

const directory = createTenantDirectory("");
const menuSource = createMenuSource("");

describe("StaticMenuSource", () => {
  it("отдаёт меню тенанта без клиентского запроса", async () => {
    const tenant = await resolveTenant({ slug: "arabica" }, directory);
    const menu = await menuSource.getMenu(tenant);

    expect(menu.categories).toEqual(["Салаты", "Горячее"]);
    expect(menu.items.map((item) => item.name)).toEqual(["Цезарь", "Плов"]);
  });

  it("для тенанта без своего меню возвращает пустой список, а не падает", async () => {
    const tenant = await resolveTenant({ slug: "plov" }, directory);
    const menu = await menuSource.getMenu(tenant);

    expect(menu.items).toHaveLength(1);
    expect(menu.items[0]?.name).toBe("Плов");
  });
});
