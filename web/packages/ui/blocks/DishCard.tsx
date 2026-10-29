import type { Dish } from "../schema/blocks";

export function DishCard({ dish }: { dish: Dish }) {
  return (
    <li data-dish-id={dish.id}>
      <h3>{dish.name}</h3>
      {dish.description ? <p>{dish.description}</p> : null}
      <p>
        {dish.price} {dish.currency}
      </p>
    </li>
  );
}
