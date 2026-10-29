import { DEFAULT_TOKENS, type Theme } from "./schema";

/**
 * 10 референсных тем. Они же понадобятся visual regression в F-07:
 * скриншоты блоков × эти темы.
 */
export const THEME_PRESETS: Record<string, Theme> = {
  aurum: {
    name: "aurum",
    tokens: {
      "color.bg": "#0f0e0c",
      "color.surface": "#1a1815",
      "color.accent": "#c8a96a",
      "color.text": "#f4efe6",
      "font.display": "Cormorant Garamond",
      "font.body": "Inter",
      "radius.card": "18px",
      density: "comfortable",
    },
  },
  paper: {
    name: "paper",
    tokens: {
      "color.bg": "#ffffff",
      "color.surface": "#f5f5f5",
      "color.accent": "#1f6feb",
      "color.text": "#141414",
      "font.display": "Inter",
      "font.body": "Inter",
      "radius.card": "8px",
      density: "comfortable",
    },
  },
  olive: {
    name: "olive",
    tokens: {
      "color.bg": "#f7f3e8",
      "color.surface": "#ebe4d3",
      "color.accent": "#4f6b3a",
      "color.text": "#1f2a18",
      "font.display": "Lora",
      "font.body": "Source Sans 3",
      "radius.card": "12px",
      density: "comfortable",
    },
  },
  midnight: {
    name: "midnight",
    tokens: {
      "color.bg": "#0b1220",
      "color.surface": "#121d31",
      "color.accent": "#e0b34c",
      "color.text": "#e8eef8",
      "font.display": "Playfair Display",
      "font.body": "Manrope",
      "radius.card": "16px",
      density: "compact",
    },
  },
  terracotta: {
    name: "terracotta",
    tokens: {
      "color.bg": "#fbf1e8",
      "color.surface": "#f0d8c6",
      "color.accent": "#b5482d",
      "color.text": "#2a1710",
      "font.display": "Cormorant Garamond",
      "font.body": "Inter",
      "radius.card": "20px",
      density: "spacious",
    },
  },
  sage: {
    name: "sage",
    tokens: {
      "color.bg": "#f3f7f2",
      "color.surface": "#dfeade",
      "color.accent": "#5e8060",
      "color.text": "#1d2a1e",
      "font.display": "Lora",
      "font.body": "Inter",
      "radius.card": "10px",
      density: "comfortable",
    },
  },
  monochrome: {
    name: "monochrome",
    tokens: {
      "color.bg": "#ffffff",
      "color.surface": "#ededed",
      "color.accent": "#000000",
      "color.text": "#000000",
      "font.display": "Inter",
      "font.body": "Inter",
      "radius.card": "0",
      density: "compact",
    },
  },
  bistro: {
    name: "bistro",
    tokens: {
      "color.bg": "#fff8ef",
      "color.surface": "#f4e6d2",
      "color.accent": "#b02a2a",
      "color.text": "#2b1b12",
      "font.display": "Playfair Display",
      "font.body": "Source Sans 3",
      "radius.card": "6px",
      density: "comfortable",
    },
  },
  coral: {
    name: "coral",
    tokens: {
      "color.bg": "#fff5f4",
      "color.surface": "#ffe0dc",
      "color.accent": "#d94f4f",
      "color.text": "#2c1717",
      "font.display": "Manrope",
      "font.body": "Inter",
      "radius.card": "14px",
      density: "comfortable",
    },
  },
  graphite: {
    name: "graphite",
    tokens: {
      "color.bg": "#1c1c1e",
      "color.surface": "#2a2a2d",
      "color.accent": "#d4d4d8",
      "color.text": "#f4f4f5",
      "font.display": "Roboto Slab",
      "font.body": "Manrope",
      "radius.card": "8px",
      density: "compact",
    },
  },
};

export const DEFAULT_THEME: Theme = THEME_PRESETS["paper"] ?? {
  name: "paper",
  tokens: { ...DEFAULT_TOKENS },
};
