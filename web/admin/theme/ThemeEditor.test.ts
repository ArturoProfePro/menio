import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it, vi } from "vitest";

import { ThemeEditor } from "./ThemeEditor";
import type { ThemeApi, ThemeVersion } from "./theme";

const version: ThemeVersion = {
  id: "1",
  version: 1,
  status: "published",
  tokens: {},
  blocks: {},
  createdAt: "2026-10-01T00:00:00+00:00",
};

const api: ThemeApi = {
  saveDraft: vi.fn(async () => version),
  publish: vi.fn(async () => version),
  rollback: vi.fn(async () => version),
  previewLink: vi.fn(async () => "token"),
};

describe("ThemeEditor", () => {
  it("показывает сохранение, publish, откат и preview", () => {
    const html = renderToStaticMarkup(
      createElement(ThemeEditor, { api, initialVersions: [version] }),
    );

    expect(html).toContain("JSON темы");
    expect(html).toContain("Сохранить черновик");
    expect(html).toContain("Опубликовать");
    expect(html).toContain("Откатить");
    expect(html).toContain("Preview");
    expect(html).toContain("v1");
  });
});
