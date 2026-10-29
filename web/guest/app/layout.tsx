import type { Metadata } from "next";
import { Cormorant_Garamond, Inter } from "next/font/google";
import { headers } from "next/headers";
import type { ReactNode } from "react";

import { parseTheme, type Theme } from "../../packages/ui/tokens";
import { CartProvider } from "../cart";
import { fetchTenant } from "../lib/api";
import { ThemeStyle } from "../theme/ThemeStyle";
import { createThemeDirectory, resolveThemeForTenant } from "../theme/theme";

const inter = Inter({
  subsets: ["latin", "cyrillic"],
  variable: "--font-inter",
  display: "swap",
});

const cormorant = Cormorant_Garamond({
  subsets: ["latin", "cyrillic"],
  weight: ["400", "500", "600", "700"],
  variable: "--font-cormorant",
  display: "swap",
});

export const metadata: Metadata = {
  title: "Меню заведения",
  description: "Живое меню и заказ по QR",
};

async function resolveTheme(slug: string): Promise<Theme> {
  if (slug) {
    try {
      const tenant = await fetchTenant(slug, true);
      if (tenant.theme) {
        return parseTheme({ name: tenant.slug, tokens: tenant.theme.tokens });
      }
    } catch {
      // backend недоступен — используем демо-тему
    }
  }
  return resolveThemeForTenant(slug, createThemeDirectory());
}

export default async function GuestLayout({ children }: { children: ReactNode }) {
  const requestHeaders = await headers();
  const slug = requestHeaders.get("x-tenant-slug") ?? "";
  const theme = await resolveTheme(slug);

  return (
    <html lang="ru" data-theme={theme.name} data-density={theme.tokens.density}>
      <head>
        <ThemeStyle theme={theme} />
      </head>
      <body className={`${inter.variable} ${cormorant.variable}`}>
        <CartProvider>{children}</CartProvider>
      </body>
    </html>
  );
}
