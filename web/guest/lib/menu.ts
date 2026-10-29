/**
 * Источник меню для гостя.
 *
 * В C-01 это демо/ENV-источник: реальный API меню появится вместе с гостевым
 * чтением backend. Важно, что источник асинхронный и вызывается на сервере.
 */

import type { Tenant } from "./tenant";

export type GuestMenuItem = {
  posId: string;
  name: string;
  description?: string;
  price: string;
  currency: string;
};

export type GuestMenu = {
  categories: string[];
  items: GuestMenuItem[];
};

export interface MenuSource {
  getMenu(tenant: Tenant): Promise<GuestMenu>;
}

const DEMO_MENUS: Record<string, GuestMenu> = {
  arabica: {
    categories: ["Салаты", "Горячее"],
    items: [
      {
        posId: "p-1",
        name: "Цезарь",
        description: "Романо, курица, пармезан",
        price: "2900.00",
        currency: "KZT",
      },
      {
        posId: "p-2",
        name: "Плов",
        description: "Баранина, рис, зира",
        price: "3400.00",
        currency: "KZT",
      },
    ],
  },
  plov: {
    categories: ["Горячее"],
    items: [
      {
        posId: "p-2",
        name: "Плов",
        description: "Баранина, рис, зира",
        price: "3400.00",
        currency: "KZT",
      },
    ],
  },
  default: {
    categories: [],
    items: [],
  },
};

export class StaticMenuSource implements MenuSource {
  constructor(private readonly menus: Record<string, GuestMenu>) {}

  async getMenu(tenant: Tenant): Promise<GuestMenu> {
    return this.menus[tenant.slug] ?? this.menus.default ?? { categories: [], items: [] };
  }
}

export function createMenuSource(raw = process.env.MENIO_GUEST_MENU_JSON): MenuSource {
  if (!raw) return new StaticMenuSource(DEMO_MENUS);

  const parsed: unknown = JSON.parse(raw);
  if (typeof parsed !== "object" || parsed === null || Array.isArray(parsed)) {
    throw new Error("MENIO_GUEST_MENU_JSON должен быть JSON-объектом slug -> меню");
  }
  return new StaticMenuSource(parsed as Record<string, GuestMenu>);
}
