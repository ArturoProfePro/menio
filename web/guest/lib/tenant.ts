/**
 * Резолв тенанта для гостевого приложения.
 *
 * Тенант определяется по slug в URL или по поддомену `{slug}.menio.kz`.
 * Неизвестный/некорректный host или slug — TenantNotFoundError, страница
 * превращает его в 404. Никакого клиентского JS для этого не нужно.
 */

export type Tenant = {
  id: string;
  slug: string;
  name: string;
  currency: string;
};

export interface TenantDirectory {
  findBySlug(slug: string): Promise<Tenant | null>;
}

export class TenantNotFoundError extends Error {
  constructor(message = "tenant not found") {
    super(message);
    this.name = "TenantNotFoundError";
  }
}

const PLATFORM_DOMAIN = "menio.kz";

export function resolveTenantSlug(hostname: string): string | null {
  const host = hostname.split(":")[0]?.toLowerCase().trim() ?? "";
  if (!host) return null;

  if (!host.endsWith(`.${PLATFORM_DOMAIN}`)) return null;

  const slug = host.slice(0, -(PLATFORM_DOMAIN.length + 1));
  if (!slug || slug.includes(".")) return null;

  return /^[a-z0-9][a-z0-9-]{1,61}[a-z0-9]$/.test(slug) ? slug : null;
}

export const DEMO_TENANTS: Tenant[] = [
  {
    id: "demo-arabica",
    slug: "arabica",
    name: "Arabica",
    currency: "KZT",
  },
  {
    id: "demo-plov",
    slug: "plov",
    name: "Плов House",
    currency: "KZT",
  },
];

export class StaticTenantDirectory implements TenantDirectory {
  private readonly tenants: Map<string, Tenant>;

  constructor(tenants: Tenant[]) {
    this.tenants = new Map(tenants.map((tenant) => [tenant.slug.toLowerCase(), tenant]));
  }

  async findBySlug(slug: string): Promise<Tenant | null> {
    return this.tenants.get(slug.toLowerCase()) ?? null;
  }
}

export function createTenantDirectory(raw = process.env.MENIO_GUEST_TENANTS): TenantDirectory {
  if (!raw) return new StaticTenantDirectory(DEMO_TENANTS);

  const parsed: unknown = JSON.parse(raw);
  if (!Array.isArray(parsed)) {
    throw new Error("MENIO_GUEST_TENANTS должен быть JSON-массивом тенантов");
  }
  return new StaticTenantDirectory(parsed as Tenant[]);
}

export async function resolveTenant(
  input: { host?: string; slug?: string },
  directory: TenantDirectory,
): Promise<Tenant> {
  const slug = input.slug?.trim().toLowerCase() || resolveTenantSlug(input.host ?? "");
  if (!slug) throw new TenantNotFoundError("tenant slug is missing");

  const tenant = await directory.findBySlug(slug);
  if (!tenant) throw new TenantNotFoundError(`tenant ${slug} not found`);
  return tenant;
}
