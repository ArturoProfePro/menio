import { fetchMenu, fetchTenant, type ApiMenuItem } from "./api";
import { createMenuSource } from "./menu";
import { createTenantDirectory, resolveTenant } from "./tenant";

export type LoadedGuest = {
  slug: string;
  name: string;
  currency: string;
  venueId: string;
  items: ApiMenuItem[];
  heroImage: string;
  heroTitle: string;
  heroSubtitle: string;
  source: "api" | "demo";
};

function text(value: unknown, fallback: string): string {
  return typeof value === "string" && value.length > 0 ? value : fallback;
}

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
    const hero = tenant.theme?.blocks?.hero;
    const heroObject =
      typeof hero === "object" && hero !== null ? (hero as Record<string, unknown>) : {};

    return {
      slug: tenant.slug,
      name: tenant.name,
      currency: tenant.venue.currency,
      venueId: tenant.venue.id,
      items: menu.items,
      heroImage: text(heroObject.image, "/food/hero.jpg"),
      heroTitle: text(heroObject.title, tenant.name),
      heroSubtitle: text(heroObject.subtitle, "Живое меню и заказ по QR"),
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
        category: null,
      })),
      heroImage: "/food/hero.jpg",
      heroTitle: tenant.name,
      heroSubtitle: "Живое меню и заказ по QR",
      source: "demo",
    };
  }
}
