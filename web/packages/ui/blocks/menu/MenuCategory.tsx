import { MenuItemCard } from "./MenuItemCard";
import type { MenuCategory as MenuCategoryData } from "./schema";

export function MenuCategory({ category }: { category: MenuCategoryData }) {
  const headingId = `category-${category.id}`;

  return (
    <section data-block="menu-category" aria-labelledby={headingId}>
      <h2 id={headingId}>{category.name}</h2>
      {category.items.length === 0 ? (
        <p>В категории пока нет позиций</p>
      ) : (
        <ul>
          {category.items.map((item) => (
            <li key={item.id}>
              <MenuItemCard item={item} />
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
