import { describe, expect, it } from "vitest";

import { applyItemUpdate, validatePatch, visibleToGuest, type AdminMenuItem } from "./menuAdmin";

const item: AdminMenuItem = {
  id: "1",
  posId: "p-1",
  name: "Плов",
  price: "2900.00",
  currency: "KZT",
  isStopList: false,
  isActive: true,
};

describe("menu admin", () => {
  it("валидирует цену и пустой патч", () => {
    expect(validatePatch({ price: "3100.00" })).toEqual([]);
    expect(validatePatch({ price: "-1" })).toHaveLength(1);
    expect(validatePatch({})).toHaveLength(1);
  });

  it("не считает гостевой позицию в стоп-листе или скрытую", () => {
    expect(visibleToGuest(item)).toBe(true);
    expect(visibleToGuest({ ...item, isStopList: true })).toBe(false);
    expect(visibleToGuest({ ...item, isActive: false })).toBe(false);
  });

  it("применяет обновление по posId", () => {
    const updated = { ...item, price: "3100.00", isStopList: true };
    const items = applyItemUpdate([item, { ...item, id: "2", posId: "p-2" }], updated);

    expect(items[0]?.price).toBe("3100.00");
    expect(items[1]?.price).toBe("2900.00");
    expect(items[0]?.isStopList).toBe(true);
  });
});
