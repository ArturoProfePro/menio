const PLATFORM_DOMAIN = "menio.kz";
const SLUG = /^[a-z0-9][a-z0-9-]{1,61}[a-z0-9]$/;

export function slugFromHost(hostname: string): string | null {
  const host = hostname.split(":")[0]?.toLowerCase().trim() ?? "";
  if (!host.endsWith(`.${PLATFORM_DOMAIN}`)) return null;

  const slug = host.slice(0, -(PLATFORM_DOMAIN.length + 1));
  return !slug || slug.includes(".") || !SLUG.test(slug) ? null : slug;
}

/**
 * /checkout и /order/{id} живут вне тенантского пути, но знают тенанта
 * из query (?tenant=aurum). Без этого layout отдаёт дефолтную тему.
 */
export function slugFromQuery(
  pathname: string,
  searchParams: Pick<URLSearchParams, "get">,
): string | null {
  const first = pathname
    .toLowerCase()
    .split("/")
    .filter(Boolean)[0];

  if (first !== "checkout" && first !== "order") return null;

  const tenant = searchParams.get("tenant")?.toLowerCase().trim();
  return tenant && SLUG.test(tenant) ? tenant : null;
}

/**
 * /v/{venue}/{table} — первый сегмент служебный, тенант во втором.
 * Обычный тенант живёт в /{slug}.
 */
export function slugFromPath(pathname: string): string | null {
  const parts = pathname
    .toLowerCase()
    .split("/")
    .filter(Boolean);

  const candidate = parts[0] === "v" ? parts[1] : parts[0];
  return candidate && SLUG.test(candidate) ? candidate : null;
}
