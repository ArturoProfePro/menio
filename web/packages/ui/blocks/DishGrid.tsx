import type { DishGridBlock } from "../schema/blocks";
import { DishCard } from "./DishCard";

export function DishGrid({ title, items }: DishGridBlock) {
  return (
    <section data-block="dish-grid">
      {title ? <h2>{title}</h2> : null}
      {items.length === 0 ? (
        <p>Меню пока пустое</p>
      ) : (
        <ul>
          {items.map((dish) => (
            <DishCard key={dish.id} dish={dish} />
          ))}
        </ul>
      )}
    </section>
  );
}
