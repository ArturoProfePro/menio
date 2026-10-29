import { z } from "zod";

/**
 * Схема меню для блока меню. Деньги — десятичная строка; на клиенте они
 * переводятся в минорные единицы (тийы), чтобы не считать float.
 */

const text = z.string().trim().min(1);
const money = z.string().regex(/^\d+(?:\.\d{1,2})?$/, "price должен быть десятичной строкой");
const currency = z.string().regex(/^[A-Z]{3}$/, "валюта — три заглавные буквы");

export const modifierOptionSchema = z
  .object({
    id: text,
    name: text,
    price: money.default("0"),
    default: z.boolean().optional(),
  })
  .strict();

export const modifierGroupSchema = z
  .object({
    id: text,
    name: text,
    required: z.boolean().default(false),
    multiple: z.boolean().default(false),
    options: z.array(modifierOptionSchema).min(1),
  })
  .strict();

export const menuItemSchema = z
  .object({
    id: text,
    name: text,
    description: z.string().optional(),
    price: money,
    currency,
    isStopList: z.boolean().default(false),
    modifierGroups: z.array(modifierGroupSchema).default([]),
  })
  .strict();

export const menuCategorySchema = z
  .object({
    id: text,
    name: text,
    items: z.array(menuItemSchema).default([]),
  })
  .strict();

export const menuCatalogSchema = z
  .object({
    categories: z.array(menuCategorySchema).default([]),
  })
  .strict();

export type ModifierOption = z.infer<typeof modifierOptionSchema>;
export type ModifierGroup = z.infer<typeof modifierGroupSchema>;
export type MenuItem = z.infer<typeof menuItemSchema>;
export type MenuCategory = z.infer<typeof menuCategorySchema>;
export type MenuCatalog = z.infer<typeof menuCatalogSchema>;

export function parseMenuCatalog(input: unknown): MenuCatalog {
  const result = menuCatalogSchema.safeParse(input);
  if (!result.success) {
    const details = result.error.issues
      .map((issue) => `${issue.path.join(".")}: ${issue.message}`)
      .join("; ");
    throw new Error(`Некорректное меню: ${details}`);
  }
  return result.data;
}
