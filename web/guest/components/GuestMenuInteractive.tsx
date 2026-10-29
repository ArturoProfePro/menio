"use client";

import Link from "next/link";

import { useCart } from "../cart";
import { formatMinor } from "../cart/money";
import type { ApiMenuItem } from "../lib/api";

export function GuestMenuInteractive({
  tenantSlug,
  tenantName,
  venueId,
  tableLabel,
  items,
}: {
  tenantSlug: string;
  tenantName: string;
  venueId: string;
  tableLabel?: string;
  items: ApiMenuItem[];
}) {
  const { add, count, subtotalMinor } = useCart();
  const checkoutHref = `/checkout?tenant=${encodeURIComponent(tenantSlug)}&venue=${encodeURIComponent(venueId)}${
    tableLabel ? `&table=${encodeURIComponent(tableLabel)}` : ""
  }`;

  return (
    <main>
      <header>
        <h1>{tenantName}</h1>
        <p>{tableLabel ? `Стол ${tableLabel}` : "Меню заведения"}</p>
      </header>

      <nav aria-label="Корзина">
        <Link href={checkoutHref}>
          Корзина: {count} · {formatMinor(subtotalMinor, "KZT")}
        </Link>
      </nav>

      {items.length === 0 ? (
        <p>Меню пока пустое</p>
      ) : (
        <ul>
          {items.map((item) => (
            <li key={item.pos_id} data-pos-id={item.pos_id}>
              <h2>{item.name}</h2>
              {item.description ? <p>{item.description}</p> : null}
              <p>
                {item.price} {item.currency}
              </p>
              <button
                type="button"
                onClick={() =>
                  add({
                    itemId: item.pos_id,
                    name: item.name,
                    currency: item.currency,
                    quantity: 1,
                    displayUnitPrice: item.price,
                    modifierOptionIds: [],
                  })
                }
              >
                Добавить
              </button>
            </li>
          ))}
        </ul>
      )}
    </main>
  );
}
