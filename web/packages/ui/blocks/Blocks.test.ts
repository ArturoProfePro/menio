import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";

import { BLOCK_TYPES } from "../schema/blocks";
import { BlockValidationError, Blocks } from "./Blocks";
import { BLOCK_COMPONENTS } from "./registry";

const dish = {
  id: "p-1",
  name: "Цезарь",
  description: "Романо, курица, пармезан",
  price: "2900.00",
  currency: "KZT",
};

const config = {
  version: 1,
  blocks: [
    { type: "hero", title: "Arabica" },
    { type: "category-strip", categories: [{ id: "cat-1", name: "Салаты" }] },
    { type: "dish-grid", items: [dish] },
    { type: "featured", title: "Хиты", items: [dish] },
    { type: "contacts", address: "Алматы, Абая 1" },
  ],
};

describe("Blocks", () => {
  it("рендерит все блоки в порядке конфига", () => {
    const html = renderToStaticMarkup(createElement(Blocks, { config }));

    const positions = BLOCK_TYPES.map((type) => html.indexOf(`data-block="${type}"`));
    expect(positions.every((position) => position >= 0)).toBe(true);
    expect(positions).toEqual([...positions].sort((a, b) => a - b));

    expect(html).toContain("Arabica");
    expect(html).toContain("Цезарь");
    expect(html).toContain("Алматы, Абая 1");
  });

  it("неизвестный блок не превращается в пустой экран", () => {
    const badConfig = { version: 1, blocks: [{ type: "gallery", images: [] }] };

    expect(() => renderToStaticMarkup(createElement(Blocks, { config: badConfig }))).toThrow(
      BlockValidationError,
    );

    try {
      renderToStaticMarkup(createElement(Blocks, { config: badConfig }));
    } catch (error) {
      expect(error).toBeInstanceOf(BlockValidationError);
      expect((error as BlockValidationError).message).toContain("blocks.0");
    }
  });

  it("реестр содержит ровно пять блоков", () => {
    expect(Object.keys(BLOCK_COMPONENTS).sort()).toEqual([...BLOCK_TYPES].sort());
  });
});
