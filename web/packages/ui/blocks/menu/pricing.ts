import type { MenuItem } from "./schema";

/**
 * Деньги считаются в минорных единицах (тийы), целыми числами.
 * Никаких float: 0.1 + 0.2 в цене блюда — это баг в чеке.
 */

export type SelectedModifiers = Record<string, readonly string[]>;

const MONEY = /^(\d+)(?:\.(\d{1,2}))?$/;

export function parseMoneyToMinor(value: string): number {
  const match = MONEY.exec(value);
  if (!match) throw new Error(`неверная денежная строка: ${value}`);

  const whole = Number(match[1]);
  const fraction = Number((match[2] ?? "").padEnd(2, "0"));
  return whole * 100 + fraction;
}

export function formatMinor(minor: number, currency: string): string {
  if (!Number.isInteger(minor) || minor < 0) {
    throw new Error("сумма должна быть неотрицательным целым числом минорных единиц");
  }
  const whole = Math.trunc(minor / 100);
  const fraction = String(minor % 100).padStart(2, "0");
  return `${whole}.${fraction} ${currency}`;
}

export function defaultSelection(item: MenuItem): SelectedModifiers {
  const selected: SelectedModifiers = {};
  for (const group of item.modifierGroups) {
    const defaults = group.options.filter((option) => option.default).map((option) => option.id);
    if (defaults.length > 0) selected[group.id] = defaults;
  }
  return selected;
}

export function calculateUnitPrice(item: MenuItem, selected: SelectedModifiers): number {
  let total = parseMoneyToMinor(item.price);

  for (const group of item.modifierGroups) {
    const chosen = new Set(selected[group.id] ?? []);
    for (const option of group.options) {
      if (chosen.has(option.id)) total += parseMoneyToMinor(option.price);
    }
  }

  return total;
}

export function calculateLineTotal(
  item: MenuItem,
  selected: SelectedModifiers,
  quantity: number,
): number {
  if (!Number.isInteger(quantity) || quantity < 1) {
    throw new Error("количество должно быть целым и больше нуля");
  }
  return calculateUnitPrice(item, selected) * quantity;
}

export function toggleOption(
  selected: SelectedModifiers,
  groupId: string,
  optionId: string,
  multiple: boolean,
): SelectedModifiers {
  const current = selected[groupId] ?? [];
  if (!multiple) return { ...selected, [groupId]: [optionId] };

  const next = current.includes(optionId)
    ? current.filter((id) => id !== optionId)
    : [...current, optionId];
  return { ...selected, [groupId]: next };
}
