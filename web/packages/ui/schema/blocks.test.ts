import { describe, expect, it } from "vitest";

import { BLOCK_TYPES, pageConfigSchema } from "./blocks";

const dish = {
  id: "p-1",
  name: "Цезарь",
  description: "Романо, курица, пармезан",
  price: "2900.00",
  currency: "KZT",
};

const allBlocks = [
  { type: "hero", title: "Arabica", subtitle: "Кухня Средиземноморья" },
  { type: "category-strip", categories: [{ id: "cat-1", name: "Салаты" }] },
  { type: "dish-grid", items: [dish] },
  { type: "featured", title: "Хиты", items: [dish] },
  { type: "contacts", address: "Алматы, Абая 1", phone: "+7 700 000 00 00" },
];

describe("pageConfigSchema", () => {
  it("принимает все пять блоков и сохраняет порядок", () => {
    const parsed = pageConfigSchema.parse({ version: 1, blocks: allBlocks });

    expect(parsed.blocks.map((block) => block.type)).toEqual([...BLOCK_TYPES]);
  });

  it("неизвестный блок — ошибка валидации", () => {
    const result = pageConfigSchema.safeParse({
      version: 1,
      blocks: [{ type: "gallery", images: [] }],
    });

    expect(result.success).toBe(false);
  });

  it("пропущенное обязательное поле — ошибка", () => {
    const result = pageConfigSchema.safeParse({
      version: 1,
      blocks: [{ type: "hero", subtitle: "Без заголовка" }],
    });

    expect(result.success).toBe(false);
  });

  it("лишнее поле отклоняется strict-схемой", () => {
    const result = pageConfigSchema.safeParse({
      version: 1,
      blocks: [{ type: "hero", title: "Arabica", evil: true }],
    });

    expect(result.success).toBe(false);
  });

  it("пустой список блоков — ошибка", () => {
    expect(pageConfigSchema.safeParse({ version: 1, blocks: [] }).success).toBe(false);
  });

  it("цена — только десятичная строка", () => {
    const result = pageConfigSchema.safeParse({
      version: 1,
      blocks: [{ type: "dish-grid", items: [{ ...dish, price: 2900 }] }],
    });

    expect(result.success).toBe(false);
  });
});
