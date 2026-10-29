import type { CreateOrderPayload, OrderView } from "../checkout/order";

const CLIENT_BASE = process.env.NEXT_PUBLIC_MENIO_API_URL ?? "http://localhost:8000";
const SERVER_BASE = process.env.MENIO_API_URL ?? "http://127.0.0.1:8000";

export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

export type ApiVenue = {
  id: string;
  name: string;
  address: string | null;
  currency: string;
};

export type ApiTheme = {
  tokens: Record<string, string>;
  blocks: Record<string, unknown>;
};

export type ApiTenant = {
  id: string;
  slug: string;
  name: string;
  venue: ApiVenue;
  theme: ApiTheme | null;
};

export type ApiMenuItem = {
  pos_id: string;
  name: string;
  description: string | null;
  price: string;
  currency: string;
  photo_key: string | null;
  category: string | null;
};

export type ApiMenu = {
  tenant_slug: string;
  venue_id: string;
  items: ApiMenuItem[];
};

function base(server: boolean): string {
  return server ? SERVER_BASE.replace(/\/$/, "") : CLIENT_BASE.replace(/\/$/, "");
}

async function getJson<T>(path: string, server: boolean): Promise<T> {
  const response = await fetch(`${base(server)}${path}`, { cache: "no-store" });
  if (!response.ok) {
    throw new ApiError(`menio api: ${response.status}`, response.status);
  }
  return (await response.json()) as T;
}

export async function fetchTenant(slug: string, server = false): Promise<ApiTenant> {
  return getJson<ApiTenant>(`/api/v1/public/tenants/${encodeURIComponent(slug)}`, server);
}

export async function fetchMenu(slug: string, server = false): Promise<ApiMenu> {
  return getJson<ApiMenu>(`/api/v1/public/tenants/${encodeURIComponent(slug)}/menu`, server);
}

export async function createPublicOrder(
  tenantSlug: string,
  payload: CreateOrderPayload,
): Promise<OrderView> {
  const response = await fetch(`${base(false)}/api/v1/public/orders`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ tenant_slug: tenantSlug, ...payload }),
  });
  if (!response.ok) {
    const detail = await response.text();
    throw new ApiError(detail || `menio api: ${response.status}`, response.status);
  }
  return (await response.json()) as OrderView;
}

export async function getPublicOrder(
  tenantSlug: string,
  orderId: string,
): Promise<OrderView> {
  return getJson<OrderView>(
    `/api/v1/public/tenants/${encodeURIComponent(tenantSlug)}/orders/${orderId}`,
    false,
  );
}
