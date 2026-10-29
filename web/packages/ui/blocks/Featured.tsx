import type { FeaturedBlock } from "../schema/blocks";
import { DishCard } from "./DishCard";

export function Featured({ title, items }: FeaturedBlock) {
  return (
    <section data-block="featured">
      <h2>{title}</h2>
      <ul>
        {items.map((dish) => (
          <DishCard key={dish.id} dish={dish} />
        ))}
      </ul>
    </section>
  );
}
