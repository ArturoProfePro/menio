import { NextResponse, type NextRequest } from "next/server";

import { ADMIN_COOKIE } from "./lib/auth";

/**
 * Auth-guard кабинета. Пока логин демонстрационный, cookie — маркер сессии;
 * настоящая проверка access-токена останется на backend.
 */
export function middleware(request: NextRequest) {
  const authorized = request.cookies.get(ADMIN_COOKIE)?.value === "1";

  if (!authorized) {
    const url = request.nextUrl.clone();
    url.pathname = "/login";
    url.searchParams.set("next", request.nextUrl.pathname);
    return NextResponse.redirect(url);
  }

  return NextResponse.next();
}

export const config = {
  matcher: ["/((?!login|api|_next/static|_next/image|favicon.ico).*)"],
};
