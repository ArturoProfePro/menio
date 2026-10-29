/**
 * Схема токенов темы.
 *
 * Тема — данные, не код. Валидатор отбрасывает неизвестные ключи с предупреждением
 * в лог и подставляет безопасный дефолт для невалидных значений. CSS-переменные
 * строятся только из известных ключей, поэтому мусор из JSON не попадает в
 * гостевой HTML.
 */

export const TOKEN_KEYS = [
  "color.bg",
  "color.surface",
  "color.accent",
  "color.text",
  "font.display",
  "font.body",
  "radius.card",
  "density",
] as const;

export type TokenKey = (typeof TOKEN_KEYS)[number];

export type ThemeTokens = Record<TokenKey, string>;

export type Theme = {
  name: string;
  tokens: ThemeTokens;
};

export const ALLOWED_FONTS = new Set([
  "Cormorant Garamond",
  "Inter",
  "Lora",
  "Manrope",
  "Playfair Display",
  "Roboto Slab",
  "Source Sans 3",
]);

export const DEFAULT_TOKENS: ThemeTokens = {
  "color.bg": "#ffffff",
  "color.surface": "#f5f5f5",
  "color.accent": "#1f6feb",
  "color.text": "#141414",
  "font.display": "Inter",
  "font.body": "Inter",
  "radius.card": "12px",
  density: "comfortable",
};

export const CSS_VARIABLES: Record<TokenKey, string> = {
  "color.bg": "--color-bg",
  "color.surface": "--color-surface",
  "color.accent": "--color-accent",
  "color.text": "--color-text",
  "font.display": "--font-display",
  "font.body": "--font-body",
  "radius.card": "--radius-card",
  density: "--density",
};

const HEX_COLOR = /^#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})$/;
const RADIUS = /^(?:0|\d+(?:\.\d+)?(?:px|rem|em|%))$/;
const THEME_NAME = /^[a-z0-9][a-z0-9-]{0,31}$/;
const DENSITIES = new Set(["compact", "comfortable", "spacious"]);

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function isValidValue(key: TokenKey, value: unknown): value is string {
  if (typeof value !== "string") return false;

  switch (key) {
    case "color.bg":
    case "color.surface":
    case "color.accent":
    case "color.text":
      return HEX_COLOR.test(value);
    case "font.display":
    case "font.body":
      return ALLOWED_FONTS.has(value);
    case "radius.card":
      return RADIUS.test(value);
    case "density":
      return DENSITIES.has(value);
  }
}

export function parseTheme(raw: unknown, fallbackName = "paper"): Theme {
  if (!isRecord(raw)) {
    console.warn("[theme] theme is not an object, using defaults");
    return { name: fallbackName, tokens: { ...DEFAULT_TOKENS } };
  }

  for (const key of Object.keys(raw)) {
    if (key !== "name" && key !== "tokens") {
      console.warn(`[theme] unknown theme field ignored: ${key}`);
    }
  }

  const name =
    typeof raw.name === "string" && THEME_NAME.test(raw.name) ? raw.name : fallbackName;
  if (typeof raw.name === "string" && !THEME_NAME.test(raw.name)) {
    console.warn(`[theme] invalid theme name ignored: ${raw.name}`);
  }

  const rawTokens = isRecord(raw.tokens) ? raw.tokens : {};
  if (!isRecord(raw.tokens)) {
    console.warn("[theme] tokens are not an object, using defaults");
  }

  for (const key of Object.keys(rawTokens)) {
    if (!TOKEN_KEYS.includes(key as TokenKey)) {
      console.warn(`[theme] unknown token ignored: ${key}`);
    }
  }

  const tokens: ThemeTokens = { ...DEFAULT_TOKENS };
  for (const key of TOKEN_KEYS) {
    const value = rawTokens[key];
    if (value === undefined) continue;
    if (!isValidValue(key, value)) {
      console.warn(`[theme] invalid token ${key}, using default`);
      continue;
    }
    tokens[key] = value;
  }

  return { name, tokens };
}

export function tokensToCssVariables(tokens: ThemeTokens): Record<string, string> {
  const variables: Record<string, string> = {};
  for (const key of TOKEN_KEYS) {
    const value = tokens[key];
    variables[CSS_VARIABLES[key]] = key.startsWith("font.") ? `"${value}"` : value;
  }
  return variables;
}

export function themeToCss(theme: Theme): string {
  const variables = tokensToCssVariables(theme.tokens);
  const declarations = Object.entries(variables)
    .map(([variable, value]) => `  ${variable}: ${value};`)
    .join("\n");
  return `:root[data-theme="${theme.name}"] {\n${declarations}\n}`;
}
