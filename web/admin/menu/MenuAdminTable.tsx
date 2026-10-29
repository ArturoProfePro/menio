"use client";

import { useState } from "react";

import {
  applyItemUpdate,
  validatePatch,
  visibleToGuest,
  type AdminMenuItem,
  type MenuAdminApi,
  type MenuItemPatch,
} from "./menuAdmin";

export function MenuAdminTable({
  api,
  initialItems,
}: {
  api: MenuAdminApi;
  initialItems: AdminMenuItem[];
}) {
  const [items, setItems] = useState(initialItems);
  const [errors, setErrors] = useState<string[]>([]);
  const [pendingPosId, setPendingPosId] = useState<string | null>(null);

  async function update(posId: string, patch: MenuItemPatch) {
    const problems = validatePatch(patch);
    if (problems.length > 0) {
      setErrors(problems);
      return;
    }

    setErrors([]);
    setPendingPosId(posId);
    try {
      const updated = await api.updateItem(posId, patch);
      setItems((current) => applyItemUpdate(current, updated));
    } catch {
      setErrors(["Не удалось сохранить изменение. Попробуйте ещё раз."]);
    } finally {
      setPendingPosId(null);
    }
  }

  return (
    <section>
      <h1>Меню</h1>

      {errors.length > 0 ? (
        <ul role="alert">
          {errors.map((error) => (
            <li key={error}>{error}</li>
          ))}
        </ul>
      ) : null}

      <table>
        <thead>
          <tr>
            <th>Позиция</th>
            <th>Цена</th>
            <th>Гость</th>
            <th>Действия</th>
          </tr>
        </thead>
        <tbody>
          {items.map((item) => (
            <MenuRow
              key={item.id}
              item={item}
              pending={pendingPosId === item.posId}
              onUpdate={(patch) => void update(item.posId, patch)}
            />
          ))}
        </tbody>
      </table>
    </section>
  );
}

function MenuRow({
  item,
  pending,
  onUpdate,
}: {
  item: AdminMenuItem;
  pending: boolean;
  onUpdate: (patch: MenuItemPatch) => void;
}) {
  const [price, setPrice] = useState(item.price);

  return (
    <tr data-pos-id={item.posId} data-stop-list={String(item.isStopList)}>
      <td>{item.name}</td>
      <td>
        <input
          aria-label={`Цена ${item.name}`}
          value={price}
          onChange={(event) => setPrice(event.target.value)}
          inputMode="decimal"
        />
        <button type="button" disabled={pending} onClick={() => onUpdate({ price })}>
          Сохранить цену
        </button>
      </td>
      <td>{visibleToGuest(item) ? "видна" : "скрыта"}</td>
      <td>
        <button
          type="button"
          disabled={pending}
          onClick={() => onUpdate({ isStopList: !item.isStopList })}
        >
          {item.isStopList ? "Убрать из стоп-листа" : "В стоп-лист"}
        </button>
        <button
          type="button"
          disabled={pending}
          onClick={() => onUpdate({ isActive: !item.isActive })}
        >
          {item.isActive ? "Скрыть" : "Показать"}
        </button>
      </td>
    </tr>
  );
}
