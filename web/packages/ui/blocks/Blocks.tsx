import type { ReactNode } from "react";

import { pageConfigSchema, type PageConfig } from "../schema/blocks";
import { renderBlock } from "./registry";

export class BlockValidationError extends Error {
  readonly issues: string[];

  constructor(issues: string[]) {
    super(`Некорректный конфиг блоков: ${issues.join("; ")}`);
    this.name = "BlockValidationError";
    this.issues = issues;
  }
}

export function parsePageConfig(input: unknown): PageConfig {
  const result = pageConfigSchema.safeParse(input);
  if (!result.success) {
    throw new BlockValidationError(
      result.error.issues.map((issue) => `${issue.path.join(".")}: ${issue.message}`),
    );
  }
  return result.data;
}

/**
 * Рендерер: валидирует конфиг и рисует блоки в порядке массива.
 * Неизвестный блок — BlockValidationError, а не пустой экран.
 */
export function Blocks({ config }: { config: unknown }): ReactNode {
  const page = parsePageConfig(config);
  return <>{page.blocks.map((block, index) => renderBlock(block, `${block.type}-${index}`))}</>;
}
