"use client";

import { useId, useState } from "react";

import styles from "./MenuItemCard.module.css";
import {
  calculateLineTotal,
  defaultSelection,
  formatMinor,
  toggleOption,
  type SelectedModifiers,
} from "./pricing";
import type { MenuItem, ModifierGroup } from "./schema";

export type MenuItemCardProps = {
  item: MenuItem;
};

function ModifierGroupField({
  itemId,
  group,
  selected,
  onChange,
}: {
  itemId: string;
  group: ModifierGroup;
  selected: SelectedModifiers;
  onChange: (optionId: string) => void;
}) {
  const chosen = new Set(selected[group.id] ?? []);
  const inputType = group.multiple ? "checkbox" : "radio";
  const name = `${itemId}-${group.id}`;

  return (
    <fieldset className={styles.modifiers}>
      <legend className={styles.legend}>
        {group.name}
        {group.required ? " (обязательно)" : ""}
      </legend>
      {group.options.map((option) => (
        <label key={option.id} className={styles.option} htmlFor={`${name}-${option.id}`}>
          <input
            id={`${name}-${option.id}`}
            name={name}
            type={inputType}
            checked={chosen.has(option.id)}
            onChange={() => onChange(option.id)}
          />
          <span>
            {option.name}
            {option.price !== "0" ? ` +${option.price}` : ""}
          </span>
        </label>
      ))}
    </fieldset>
  );
}

export function MenuItemCard({ item }: MenuItemCardProps) {
  const [selected, setSelected] = useState<SelectedModifiers>(() => defaultSelection(item));
  const [quantity, setQuantity] = useState(1);
  const nameId = useId();
  const descriptionId = useId();

  const total = calculateLineTotal(item, selected, quantity);

  return (
    <article
      className={`${styles.card}${item.isStopList ? ` ${styles.stopList}` : ""}`}
      role="group"
      aria-labelledby={nameId}
      aria-describedby={item.description ? descriptionId : undefined}
      aria-disabled={item.isStopList ? true : undefined}
      data-stop-list={item.isStopList ? "true" : "false"}
    >
      <h3 id={nameId}>{item.name}</h3>
      {item.description ? <p id={descriptionId}>{item.description}</p> : null}

      {item.isStopList ? (
        <p role="status">Стоп-лист — временно недоступно</p>
      ) : (
        <>
          {item.modifierGroups.map((group) => (
            <ModifierGroupField
              key={group.id}
              itemId={item.id}
              group={group}
              selected={selected}
              onChange={(optionId) =>
                setSelected((current) =>
                  toggleOption(current, group.id, optionId, group.multiple),
                )
              }
            />
          ))}

          <div className={styles.quantity}>
            <button
              type="button"
              aria-label="Уменьшить количество"
              onClick={() => setQuantity((value) => Math.max(1, value - 1))}
              disabled={quantity <= 1}
            >
              −
            </button>
            <output aria-label="Количество">{quantity}</output>
            <button
              type="button"
              aria-label="Увеличить количество"
              onClick={() => setQuantity((value) => value + 1)}
            >
              +
            </button>
          </div>

          <p className={styles.price} aria-live="polite" aria-label="Итого">
            {formatMinor(total, item.currency)}
          </p>
        </>
      )}
    </article>
  );
}
