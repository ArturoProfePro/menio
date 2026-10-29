import type { CategoryStripBlock } from "../schema/blocks";

export function CategoryStrip({ title, categories }: CategoryStripBlock) {
  return (
    <nav data-block="category-strip" aria-label={title ?? "Категории меню"}>
      {title ? <h2>{title}</h2> : null}
      <ul>
        {categories.map((category) => (
          <li key={category.id} data-category-id={category.id}>
            {category.name}
          </li>
        ))}
      </ul>
    </nav>
  );
}
