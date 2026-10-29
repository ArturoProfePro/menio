import { describe, expect, it } from "vitest";

import {
  calculateLineTotal,
  calculateUnitPrice,
  defaultSelection,
  formatMinor,
  parseMoneyToMinor,
  toggleOption,
} from "./pricing";
import type { MenuItem } from "./schema";

const item: MenuItem = {
  id: "p-1",
  name: "Плов",
  price: "2900.00",
  currency: "KZT",
  isStopList: false,
  modifierGroups: [
    {
      id: "extras",
      name: "Добавки",
      required: false,
      multiple: true,
      options: [
        { id: "cheese", name: "Сыр", price: "200.50", default: true },
        { id: "egg", name: "Яйцо", price: "100" },
      ],
    },
  ],
};

describe("money in minor units", () => {
  it("парсит строку без float", () => {
    expect(parseMoneyToMinor("2900.00")).toBe(290000);
    expect(parseMoneyToMinor("0.5")).toBe(50);
    expect(parseMoneyToMinor("100")).toBe(10000);
  });

  it("форматирует обратно вDecimal-строку", () => {
    expect(formatMinor(310050, "KZT")).toBe("3100.50 KZT");
    expect(formatMinor(10000, "KZT")).toBe("100.00 KZT");
  });

  it("невалидные деньги и количество отклоняются", () => {
    expect(() => parseMoneyToMinor("1.234")).toThrow();
    expect(() => parseMoneyToMinor("-1")).toThrow();
    expect(() => calculateLineTotal(item, {}, 0)).toThrow();
  });
});

describe("modifiers and quantity", () => {
  it("складывает базовую цену и выбранные модификаторы", () => {
    expect(calculateUnitPrice(item, { extras: ["cheese"] })).toBe(310050);
    expect(calculateUnitPrice(item, { extras: ["cheese", "egg"] })).toBe(320050);
    expect(calculateLineTotal(item, { extras: ["cheese"] }, 2)).toBe(620100);
  });

  it("по умолчанию выбирает default-опции", () => {
    expect(defaultSelection(item)).toEqual({ extras: ["cheese"] });
  });

  it("toggle работает для single и multiple", () => {
    expect(toggleOption({}, "extras", "cheese", true)).toEqual({ extras: ["cheese"] });
    expect(toggleOption({ extras: ["cheese"] }, "extras", "cheese", true)).toEqual({
      extras: [],
    });
    expect(toggleOption({ extras: ["cheese"] }, "extras", "egg", false)).toEqual({
      extras: ["egg"],
    });
  });
});
