/**
 * Определение тенанта по hostname.
 *
 * Домен тенанта: {slug}.menio.kz или кастомный домен.
 * Возвращает slug или null, если hostname не относится к платформе.
 */
const PLATFORM_DOMAIN = "menio.kz";

export function resolveTenantSlug(hostname: string): string | null {
  const host = hostname.split(":")[0]?.toLowerCase().trim() ?? "";
  if (!host) return null;

  if (!host.endsWith(`.${PLATFORM_DOMAIN}`)) return null;

  const slug = host.slice(0, -(PLATFORM_DOMAIN.length + 1));
  if (!slug || slug.includes(".")) return null;

  return /^[a-z0-9][a-z0-9-]{1,61}[a-z0-9]$/.test(slug) ? slug : null;
}
