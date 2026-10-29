import { readFileSync } from "node:fs";
import { resolve } from "node:path";

import { describe, expect, it } from "vitest";

const ROOT = resolve(process.cwd(), "packages/ui/tokens");
const COPY = resolve(process.cwd(), "guest/packages/ui/tokens");

// Guest деплоится на Vercel отдельно и не видит web/packages.
// Копия обязана совпадать с источником, иначе тема разъедется между стендами.
describe("guest tokens copy", () => {
  for (const file of ["index.ts", "presets.ts", "schema.ts"]) {
    it(`${file} совпадает с web/packages/ui/tokens`, () => {
      expect(readFileSync(resolve(COPY, file), "utf8")).toBe(
        readFileSync(resolve(ROOT, file), "utf8"),
      );
    });
  }
});
