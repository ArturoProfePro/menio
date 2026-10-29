import { NextResponse, type NextRequest } from "next/server";

import { slugFromHost, slugFromPath, slugFromQuery } from "./lib/tenantSlug";

/**
 * Прокидывает выбранный slug в заголовок запроса, чтобы layout (у него нет
 * params) поставил правильную data-theme. Никакого клиентского JS.
 */
export function middleware(request: NextRequest) {
  const slug =
    slugFromQuery(request.nextUrl.pathname, request.nextUrl.searchParams) ??
    slugFromPath(request.nextUrl.pathname) ??
    slugFromHost(request.headers.get("host") ?? "");

  if (!slug) return NextResponse.next();

  const headers = new Headers(request.headers);
  headers.set("x-tenant-slug", slug);
  return NextResponse.next({ request: { headers } });
}

export const config = {
  matcher: ["/((?!_next/static|_next/image|favicon.ico).*)"],
};
