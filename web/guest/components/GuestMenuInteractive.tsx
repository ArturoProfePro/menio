/* eslint-disable @next/next/no-img-element */

"use client";

import Link from "next/link";

import { useCart } from "../cart";
import { formatMinor } from "../cart/money";
import type { ApiMenuItem } from "../lib/api";
import styles from "./GuestMenuInteractive.module.css";

type CategoryGroup = {
  name: string;
  items: ApiMenuItem[];
};

function groupByCategory(items: ApiMenuItem[]): CategoryGroup[] {
  const groups = new Map<string, ApiMenuItem[]>();
  for (const item of items) {
    const key = item.category ?? "Меню";
    const bucket = groups.get(key) ?? [];
    bucket.push(item);
    groups.set(key, bucket);
  }
  return [...groups.entries()].map(([name, groupItems]) => ({ name, items: groupItems }));
}

function positionsLabel(count: number): string {
  const mod10 = count % 10;
  const mod100 = count % 100;
  if (mod10 === 1 && mod100 !== 11) return "позиция";
  if (mod10 >= 2 && mod10 <= 4 && (mod100 < 12 || mod100 > 14)) return "позиции";
  return "позиций";
}

export function GuestMenuInteractive({
  tenantSlug,
  tenantName,
  venueId,
  tableLabel,
  heroImage,
  heroTitle,
  heroSubtitle,
  items,
}: {
  tenantSlug: string;
  tenantName: string;
  venueId: string;
  tableLabel?: string;
  heroImage: string;
  heroTitle: string;
  heroSubtitle: string;
  items: ApiMenuItem[];
}) {
  const { add, count, subtotalMinor } = useCart();
  const groups = groupByCategory(items);
  const checkoutHref = `/checkout?tenant=${encodeURIComponent(tenantSlug)}&venue=${encodeURIComponent(venueId)}${
    tableLabel ? `&table=${encodeURIComponent(tableLabel)}` : ""
  }`;

  return (
    <div className={styles.page}>
      <header className={styles.hero}>
        <img className={styles.heroImage} src={heroImage} alt="" fetchPriority="high" />
        <div className={styles.heroShade} />
        <div className={styles.heroContent}>
          <p className={styles.kicker}>Меню заведения</p>
          <h1 className={styles.heroTitle}>{heroTitle}</h1>
          <p className={styles.heroSubtitle}>{heroSubtitle}</p>
          {tableLabel ? <span className={styles.tableBadge}>Стол {tableLabel}</span> : null}
        </div>
      </header>

      <main className={styles.main}>
        {items.length === 0 ? (
          <p className={styles.empty}>Меню пока пустое — загляните чуть позже.</p>
        ) : (
          <>
            <nav className={styles.categoryNav} aria-label="Категории меню">
              {groups.map((group, index) => (
                <a key={group.name} className={styles.categoryChip} href={`#category-${index}`}>
                  {group.name}
                </a>
              ))}
            </nav>

            {groups.map((group, index) => (
              <section key={group.name} id={`category-${index}`} className={styles.section}>
                <div className={styles.sectionHead}>
                  <h2 className={styles.sectionTitle}>{group.name}</h2>
                  <span className={styles.sectionCount}>
                    {group.items.length} {positionsLabel(group.items.length)}
                  </span>
                </div>

                <div className={styles.grid}>
                  {group.items.map((item) => (
                    <article key={item.pos_id} className={styles.card}>
                      <div className={styles.imageWrap}>
                        {item.photo_key ? (
                          <img
                            className={styles.image}
                            src={item.photo_key}
                            alt={item.name}
                            loading="lazy"
                            width={900}
                            height={600}
                          />
                        ) : (
                          <span className={styles.placeholder}>{item.name.slice(0, 1)}</span>
                        )}
                      </div>

                      <div className={styles.cardBody}>
                        <h3 className={styles.dishName}>{item.name}</h3>
                        {item.description ? (
                          <p className={styles.dishDescription}>{item.description}</p>
                        ) : null}
                        <div className={styles.cardFooter}>
                          <span className={styles.price}>
                            {item.price} {item.currency}
                          </span>
                          <button
                            type="button"
                            className={styles.addButton}
                            aria-label={`Добавить ${item.name}`}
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
                            + Добавить
                          </button>
                        </div>
                      </div>
                    </article>
                  ))}
                </div>
              </section>
            ))}
          </>
        )}
      </main>

      {count > 0 ? (
        <div className={styles.cartBar} role="region" aria-label="Корзина">
          <div className={styles.cartInfo}>
            <span>В корзине: {count}</span>
            <span className={styles.cartTotal}>{formatMinor(subtotalMinor, "KZT")}</span>
          </div>
          <Link className={styles.cartButton} href={checkoutHref}>
            К оформлению
          </Link>
        </div>
      ) : null}
    </div>
  );
}
