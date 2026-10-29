import type { ReactNode } from "react";

import type { Block, BlockType } from "../schema/blocks";
import { CategoryStrip } from "./CategoryStrip";
import { Contacts } from "./Contacts";
import { DishGrid } from "./DishGrid";
import { Featured } from "./Featured";
import { Hero } from "./Hero";

/**
 * Реестр: один тип блока = один компонент. Компилятор проверяет, что все
 * BlockType покрыты, а renderBlock сужает props по discriminant.
 */
export const BLOCK_COMPONENTS = {
  hero: Hero,
  "category-strip": CategoryStrip,
  "dish-grid": DishGrid,
  featured: Featured,
  contacts: Contacts,
} satisfies Record<BlockType, unknown>;

export function renderBlock(block: Block, key: string): ReactNode {
  switch (block.type) {
    case "hero":
      return <Hero key={key} {...block} />;
    case "category-strip":
      return <CategoryStrip key={key} {...block} />;
    case "dish-grid":
      return <DishGrid key={key} {...block} />;
    case "featured":
      return <Featured key={key} {...block} />;
    case "contacts":
      return <Contacts key={key} {...block} />;
    default: {
      const exhaustive: never = block;
      return exhaustive;
    }
  }
}
