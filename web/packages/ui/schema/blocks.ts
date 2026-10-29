import { z } from "zod";

/**
 * Схемы блоков страницы. Неизвестный блок или лишнее поле — ошибка валидации,
 * а не «тихо ничего не отрисовали». Порядок блоков = порядок массива.
 */

const text = z.string().trim().min(1);
const money = z.string().regex(/^\d+(?:\.\d{1,2})?$/, "price должен быть десятичной строкой");
const currency = z.string().regex(/^[A-Z]{3}$/, "валюта — три заглавные буквы");

const categorySchema = z
  .object({
    id: text,
    name: text,
  })
  .strict();

const dishSchema = z
  .object({
    id: text,
    name: text,
    description: z.string().optional(),
    price: money,
    currency,
    image: z.string().optional(),
  })
  .strict();

export const heroBlockSchema = z
  .object({
    type: z.literal("hero"),
    title: text,
    subtitle: z.string().optional(),
    image: z.string().optional(),
  })
  .strict();

export const categoryStripBlockSchema = z
  .object({
    type: z.literal("category-strip"),
    title: z.string().optional(),
    categories: z.array(categorySchema).default([]),
  })
  .strict();

export const dishGridBlockSchema = z
  .object({
    type: z.literal("dish-grid"),
    title: z.string().optional(),
    items: z.array(dishSchema).default([]),
  })
  .strict();

export const featuredBlockSchema = z
  .object({
    type: z.literal("featured"),
    title: text,
    items: z.array(dishSchema).default([]),
  })
  .strict();

export const contactsBlockSchema = z
  .object({
    type: z.literal("contacts"),
    title: z.string().optional(),
    address: z.string().optional(),
    phone: z.string().optional(),
    hours: z.string().optional(),
    mapUrl: z.url().optional(),
  })
  .strict();

export const BLOCK_TYPES = [
  "hero",
  "category-strip",
  "dish-grid",
  "featured",
  "contacts",
] as const;

export type BlockType = (typeof BLOCK_TYPES)[number];

export const blockSchema = z.discriminatedUnion("type", [
  heroBlockSchema,
  categoryStripBlockSchema,
  dishGridBlockSchema,
  featuredBlockSchema,
  contactsBlockSchema,
]);

export const pageConfigSchema = z
  .object({
    version: z.literal(1),
    blocks: z.array(blockSchema).min(1),
  })
  .strict();

export type HeroBlock = z.infer<typeof heroBlockSchema>;
export type CategoryStripBlock = z.infer<typeof categoryStripBlockSchema>;
export type DishGridBlock = z.infer<typeof dishGridBlockSchema>;
export type FeaturedBlock = z.infer<typeof featuredBlockSchema>;
export type ContactsBlock = z.infer<typeof contactsBlockSchema>;
export type Dish = z.infer<typeof dishSchema>;
export type Block = z.infer<typeof blockSchema>;
export type PageConfig = z.infer<typeof pageConfigSchema>;
