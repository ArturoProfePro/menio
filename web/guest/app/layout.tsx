import type { Metadata } from "next";
import { headers } from "next/headers";
import type { ReactNode } from "react";

import { ThemeStyle } from "../theme/ThemeStyle";
import { createThemeDirectory, resolveThemeForTenant } from "../theme/theme";

export const metadata: Metadata = {
  title: "Меню заведения",
  description: "Живое меню и заказ по QR",
};

export default async function GuestLayout({ children }: { children: ReactNode }) {
  const requestHeaders = await headers();
  const slug = requestHeaders.get("x-tenant-slug") ?? "";
  const theme = await resolveThemeForTenant(slug, createThemeDirectory());

  return (
    <html lang="ru" data-theme={theme.name} data-density={theme.tokens.density}>
      <head>
        <ThemeStyle theme={theme} />
      </head>
      <body>{children}</body>
    </html>
  );
}
