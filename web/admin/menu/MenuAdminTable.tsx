"use client";

import { useState } from "react";

import { Alert, EmptyState } from "../components/Feedback";
import { PageHeader } from "../components/PageHeader";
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
      <PageHeader
        eyebrow="Операции"
        title="Меню"
        description="Цены, стоп-лист и видимость для гостя. Изменения сразу попадают в QR-меню."
        actions={
          <span className="badge badge-neutral">
            {items.length} {items.length === 1 ? "позиция" : "позиций"}
          </span>
        }
      />

      {errors.length > 0 ? (
        <Alert>
          <ul>
            {errors.map((error) => (
              <li key={error}>{error}</li>
            ))}
          </ul>
        </Alert>
      ) : null}

      <div className="card">
        {items.length === 0 ? (
          <EmptyState
            title="В меню пока нет позиций"
            hint="Подключите POS или добавьте блюда — они появятся в этом списке."
          />
        ) : (
          <div className="table-wrap">
            <table className="data-table menu-table">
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
          </div>
        )}
      </div>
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
      <td>
        <div className="menu-item">
          <span className="menu-mark">{item.name.charAt(0)}</span>
          <span className="menu-name">
            <strong>{item.name}</strong>
            <small>{item.posId}</small>
          </span>
        </div>
      </td>
      <td data-label="Цена">
        <div className="price-editor">
          <input
            aria-label={`Цена ${item.name}`}
            className="input input-price"
            value={price}
            onChange={(event) => setPrice(event.target.value)}
            inputMode="decimal"
          />
          <button
            className="btn btn-secondary btn-sm"
            type="button"
            disabled={pending}
            onClick={() => onUpdate({ price })}
          >
            Сохранить цену
          </button>
        </div>
      </td>
      <td data-label="Гость">
        <div className="status-stack">
          <span className={`badge ${visibleToGuest(item) ? "badge-success" : "badge-neutral"}`}>
            <span className="badge-dot" />
            {visibleToGuest(item) ? "видна" : "скрыта"}
          </span>
          {item.isStopList ? <span className="badge badge-warn">стоп-лист</span> : null}
        </div>
      </td>
      <td data-label="Действия">
        <div className="row-actions">
          <button
            className="btn btn-ghost btn-sm"
            type="button"
            disabled={pending}
            onClick={() => onUpdate({ isStopList: !item.isStopList })}
          >
            {item.isStopList ? "Убрать из стоп-листа" : "В стоп-лист"}
          </button>
          <button
            className="btn btn-ghost btn-sm"
            type="button"
            disabled={pending}
            onClick={() => onUpdate({ isActive: !item.isActive })}
          >
            {item.isActive ? "Скрыть" : "Показать"}
          </button>
        </div>
      </td>
    </tr>
  );
}
