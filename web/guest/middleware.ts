import { NextResponse, type NextRequest } from "next/server";

const PLATFORM_DOMAIN = "menio.kz";
const SLUG = /^[a-z0-9][a-z0-9-]{1,61}[a-z0-9]$/;

function slugFromHost(hostname: string): string | null {
  const host = hostname.split(":")[0]?.toLowerCase().trim() ?? "";
  if (!host.endsWith(`.${PLATFORM_DOMAIN}`)) return null;

  const slug = host.slice(0, -(PLATFORM_DOMAIN.length + 1));
  return !slug || slug.includes(".") || !SLUG.test(slug) ? null : slug;
}

function slugFromPath(pathname: string): string | null {
  const first = pathname.split("/").filter(Boolean)[0]?.toLowerCase();
  return first && SLUG.test(first) ? first : null;
}

/**
 * Прокидывает выбранный slug в заголовок запроса, чтобы layout (у него нет
 * params) поставил правильную data-theme. Никакого клиентского JS.
 */
export function middleware(request: NextRequest) {
  const slug =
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
