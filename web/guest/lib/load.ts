import { fetchMenu, fetchTenant, type ApiMenuItem } from "./api";
import { createMenuSource } from "./menu";
import { createTenantDirectory, resolveTenant } from "./tenant";

export type LoadedGuest = {
  slug: string;
  name: string;
  currency: string;
  venueId: string;
  items: ApiMenuItem[];
  source: "api" | "demo";
};

/**
 * API-first, demo-fallback. Гость должен открываться даже если backend ещё
 * не поднят; при живом API меню/тема/точка приходят из БД.
 */
export async function loadGuest(slug: string): Promise<LoadedGuest> {
  try {
    const [tenant, menu] = await Promise.all([
      fetchTenant(slug, true),
      fetchMenu(slug, true),
    ]);
    return {
      slug: tenant.slug,
      name: tenant.name,
      currency: tenant.venue.currency,
      venueId: tenant.venue.id,
      items: menu.items,
      source: "api",
    };
  } catch {
    const tenant = await resolveTenant({ slug }, createTenantDirectory(""));
    const menu = await createMenuSource("").getMenu(tenant);
    return {
      slug: tenant.slug,
      name: tenant.name,
      currency: tenant.currency,
      venueId: "",
      items: menu.items.map((item) => ({
        pos_id: item.posId,
        name: item.name,
        description: item.description ?? null,
        price: item.price,
        currency: item.currency,
        photo_key: null,
      })),
      source: "demo",
    };
  }
}
