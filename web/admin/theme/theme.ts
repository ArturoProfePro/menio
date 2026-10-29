export type ThemeDraft = {
  tokens: Record<string, unknown>;
  blocks: Record<string, unknown>;
};

export type ThemeVersion = {
  id: string;
  version: number;
  status: "draft" | "published" | "archived" | string;
  tokens: Record<string, unknown>;
  blocks: Record<string, unknown>;
  createdAt: string;
};

export interface ThemeApi {
  saveDraft(draft: ThemeDraft): Promise<ThemeVersion>;
  publish(version: number): Promise<ThemeVersion>;
  rollback(): Promise<ThemeVersion>;
  previewLink(version: number): Promise<string>;
}

export type DraftParseResult =
  | { ok: true; draft: ThemeDraft }
  | { ok: false; error: string };

export function parseDraftText(text: string): DraftParseResult {
  try {
    const parsed: unknown = JSON.parse(text);
    if (typeof parsed !== "object" || parsed === null || Array.isArray(parsed)) {
      return { ok: false, error: "Тема должна быть JSON-объектом." };
    }
    const record = parsed as Record<string, unknown>;
    const tokens = record.tokens;
    const blocks = record.blocks;
    if (
      typeof tokens !== "object" ||
      tokens === null ||
      Array.isArray(tokens) ||
      Object.keys(tokens).length === 0
    ) {
      return { ok: false, error: "Нужен непустой объект tokens." };
    }
    if (typeof blocks !== "object" || blocks === null || Array.isArray(blocks)) {
      return { ok: false, error: "blocks должен быть объектом." };
    }
    return { ok: true, draft: { tokens: tokens as Record<string, unknown>, blocks: blocks as Record<string, unknown> } };
  } catch {
    return { ok: false, error: "Невалидный JSON." };
  }
}

export function canRollback(versions: ThemeVersion[]): boolean {
  return versions.some((version) => version.status === "archived");
}

export function previewUrl(baseUrl: string, token: string): string {
  return `${baseUrl.replace(/\/$/, "")}/preview/theme?token=${encodeURIComponent(token)}`;
}
