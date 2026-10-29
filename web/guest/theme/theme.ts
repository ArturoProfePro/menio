/**
 * Тема тенанта — данные из директории, не код.
 *
 * В C-02 директория статическая/ENV; позже её заменит API темы. Неизвестный
 * тенант получает безопасную дефолтную тему, а не пустой экран.
 */

import {
  DEFAULT_THEME,
  parseTheme,
  THEME_PRESETS,
  type Theme,
} from "../../packages/ui/tokens";

export interface ThemeDirectory {
  findBySlug(slug: string): Promise<Theme | null>;
}

const DEMO_THEMES: Record<string, Theme> = {
  arabica: THEME_PRESETS["aurum"] ?? DEFAULT_THEME,
  plov: THEME_PRESETS["olive"] ?? DEFAULT_THEME,
};

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

export class StaticThemeDirectory implements ThemeDirectory {
  constructor(private readonly themes: Record<string, Theme>) {}

  async findBySlug(slug: string): Promise<Theme | null> {
    return this.themes[slug.toLowerCase()] ?? null;
  }
}

export function createThemeDirectory(raw = process.env.MENIO_GUEST_THEMES): ThemeDirectory {
  if (!raw) return new StaticThemeDirectory(DEMO_THEMES);

  const parsed: unknown = JSON.parse(raw);
  if (!isRecord(parsed)) {
    throw new Error("MENIO_GUEST_THEMES должен быть JSON-объектом slug -> тема");
  }

  const themes: Record<string, Theme> = {};
  for (const [slug, value] of Object.entries(parsed)) {
    themes[slug.toLowerCase()] = parseTheme(value, slug.toLowerCase());
  }
  return new StaticThemeDirectory(themes);
}

export async function resolveThemeForTenant(
  slug: string,
  directory: ThemeDirectory,
): Promise<Theme> {
  return (await directory.findBySlug(slug)) ?? DEFAULT_THEME;
}
