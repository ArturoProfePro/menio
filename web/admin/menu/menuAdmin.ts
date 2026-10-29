export type AdminMenuItem = {
  id: string;
  posId: string;
  name: string;
  price: string;
  currency: string;
  isStopList: boolean;
  isActive: boolean;
};

export type MenuItemPatch = {
  price?: string;
  isStopList?: boolean;
  isActive?: boolean;
};

export interface MenuAdminApi {
  listItems(): Promise<AdminMenuItem[]>;
  updateItem(posId: string, patch: MenuItemPatch): Promise<AdminMenuItem>;
}

const MONEY = /^\d+(?:\.\d{1,2})?$/;

export function validatePatch(patch: MenuItemPatch): string[] {
  const errors: string[] = [];
  const changed =
    patch.price !== undefined || patch.isStopList !== undefined || patch.isActive !== undefined;

  if (!changed) errors.push("Нужно изменить цену, стоп-лист или видимость.");
  if (patch.price !== undefined && !MONEY.test(patch.price)) {
    errors.push("Цена — неотрицательное число с двумя знаками после точки.");
  }

  return errors;
}

export function applyItemUpdate(
  items: AdminMenuItem[],
  updated: AdminMenuItem,
): AdminMenuItem[] {
  return items.map((item) => (item.posId === updated.posId ? updated : item));
}

export function visibleToGuest(item: AdminMenuItem): boolean {
  return item.isActive && !item.isStopList;
}
