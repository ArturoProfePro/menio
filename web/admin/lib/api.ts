import { AuthError, type Session } from "./auth";
import type { AdminMenuItem, MenuItemPatch } from "../menu/menuAdmin";
import type { OrderFilter, OrderRow } from "../orders/orders";
import type { AnalyticsSummary } from "../analytics/analytics";
import type { OnboardingInput, OnboardingResult } from "../onboarding/onboarding";
import type { ThemeDraft, ThemeVersion } from "../theme/theme";

const BASE = process.env.NEXT_PUBLIC_MENIO_API_URL ?? "/api/backend";

export type ApiVenue = {
  id: string;
  name: string;
};

async function request<T>(path: string, init: RequestInit): Promise<T> {
  const response = await fetch(`${BASE}${path}`, init);
  if (!response.ok) {
    throw new AuthError(response.status === 401 ? "неверный email или пароль" : "backend недоступен");
  }
  return (await response.json()) as T;
}

export async function loginApi(
  tenantSlug: string,
  email: string,
  password: string,
): Promise<Session> {
  const tokens = await request<{ access_token: string; refresh_token: string }>(
    "/api/v1/auth/login",
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ tenant_slug: tenantSlug, email, password }),
    },
  );

  return {
    accessToken: tokens.access_token,
    refreshToken: tokens.refresh_token,
    tenantIds: [tenantSlug],
    tenantSlug,
  };
}

export async function listVenuesApi(accessToken: string): Promise<ApiVenue[]> {
  return request<ApiVenue[]>("/api/v1/tenancy/venues", {
    headers: { Authorization: `Bearer ${accessToken}` },
  });
}

type ApiMenuItem = {
  id: string;
  pos_id: string;
  name: string;
  price: string;
  currency: string;
  is_stop_list: boolean;
  is_active: boolean;
};

function toAdminMenuItem(row: ApiMenuItem): AdminMenuItem {
  return {
    id: row.id,
    posId: row.pos_id,
    name: row.name,
    price: row.price,
    currency: row.currency,
    isStopList: row.is_stop_list,
    isActive: row.is_active,
  };
}

export async function listMenuApi(accessToken: string, venueId: string): Promise<AdminMenuItem[]> {
  const rows = await request<ApiMenuItem[]>(
    `/api/v1/tenancy/menu?venue_id=${encodeURIComponent(venueId)}`,
    { headers: { Authorization: `Bearer ${accessToken}` } },
  );
  return rows.map(toAdminMenuItem);
}

export async function updateMenuItemApi(
  accessToken: string,
  venueId: string,
  posId: string,
  patch: MenuItemPatch,
): Promise<AdminMenuItem> {
  const row = await request<ApiMenuItem>(
    `/api/v1/tenancy/menu/${encodeURIComponent(posId)}?venue_id=${encodeURIComponent(venueId)}`,
    {
      method: "PATCH",
      headers: {
        Authorization: `Bearer ${accessToken}`,
        "Content-Type": "application/json",
      },
      body: JSON.stringify({
        price: patch.price,
        is_stop_list: patch.isStopList,
        is_active: patch.isActive,
      }),
    },
  );
  return toAdminMenuItem(row);
}

type ApiOrderRow = {
  id: string;
  client_order_id: string;
  status: string;
  total: string;
  currency: string;
  table_label: string | null;
  customer_name: string | null;
  created_at: string;
  items_count: number;
};

export async function listOrdersApi(
  accessToken: string,
  filter: OrderFilter,
): Promise<OrderRow[]> {
  const params = new URLSearchParams({
    date_from: filter.dateFrom,
    date_to: filter.dateTo,
  });
  if (filter.status) params.set("status", filter.status);
  if (filter.table) params.set("table_label", filter.table);

  const rows = await request<ApiOrderRow[]>(`/api/v1/tenancy/orders?${params}`, {
    headers: { Authorization: `Bearer ${accessToken}` },
  });
  return rows.map((row) => ({
    id: row.id,
    clientOrderId: row.client_order_id,
    status: row.status,
    total: row.total,
    currency: row.currency,
    tableLabel: row.table_label,
    customerName: row.customer_name,
    createdAt: row.created_at,
    itemsCount: row.items_count,
  }));
}

export async function exportOrdersApi(
  accessToken: string,
  filter: OrderFilter,
): Promise<Blob> {
  const params = new URLSearchParams({
    date_from: filter.dateFrom,
    date_to: filter.dateTo,
  });
  if (filter.status) params.set("status", filter.status);
  if (filter.table) params.set("table_label", filter.table);

  const response = await fetch(`${BASE}/api/v1/tenancy/orders/export.csv?${params}`, {
    headers: { Authorization: `Bearer ${accessToken}` },
  });
  if (!response.ok) throw new AuthError("не удалось скачать CSV");
  return response.blob();
}

type ApiAnalytics = {
  orders: number;
  revenue: string;
  average_check: string;
  top_items: { name: string; quantity: number; revenue: string }[];
};

export async function analyticsApi(
  accessToken: string,
  dateFrom: string,
  dateTo: string,
): Promise<AnalyticsSummary> {
  const params = new URLSearchParams({ date_from: dateFrom, date_to: dateTo });
  const data = await request<ApiAnalytics>(`/api/v1/tenancy/analytics?${params}`, {
    headers: { Authorization: `Bearer ${accessToken}` },
  });
  return {
    orders: data.orders,
    revenue: data.revenue,
    averageCheck: data.average_check,
    topItems: data.top_items.map((item) => ({
      name: item.name,
      quantity: item.quantity,
      revenue: item.revenue,
    })),
  };
}

export async function onboardingApi(
  accessToken: string,
  venueId: string,
  input: OnboardingInput,
): Promise<OnboardingResult> {
  return request<OnboardingResult>("/api/v1/tenancy/onboarding", {
    method: "POST",
    headers: {
      Authorization: `Bearer ${accessToken}`,
      "Content-Type": "application/json",
    },
    body: JSON.stringify({
      provider: input.provider,
      venue_id: venueId,
      base_url: input.baseUrl,
      api_key: input.apiKey,
    }),
  });
}

type ApiTheme = {
  id: string;
  version: number;
  tokens: Record<string, unknown>;
  blocks: Record<string, unknown>;
  status: string;
  created_at: string;
};

function toThemeVersion(row: ApiTheme): ThemeVersion {
  return {
    id: row.id,
    version: row.version,
    status: row.status,
    tokens: row.tokens,
    blocks: row.blocks,
    createdAt: row.created_at,
  };
}

export async function currentThemeApi(accessToken: string): Promise<ThemeVersion> {
  const row = await request<ApiTheme>("/api/v1/tenancy/theme", {
    headers: { Authorization: `Bearer ${accessToken}` },
  });
  return toThemeVersion(row);
}

export async function saveThemeDraftApi(
  accessToken: string,
  draft: ThemeDraft,
): Promise<ThemeVersion> {
  const row = await request<ApiTheme>("/api/v1/tenancy/theme/draft", {
    method: "POST",
    headers: {
      Authorization: `Bearer ${accessToken}`,
      "Content-Type": "application/json",
    },
    body: JSON.stringify(draft),
  });
  return toThemeVersion(row);
}

export async function publishThemeApi(accessToken: string, version: number): Promise<ThemeVersion> {
  const row = await request<ApiTheme>(`/api/v1/tenancy/theme/publish/${version}`, {
    method: "POST",
    headers: { Authorization: `Bearer ${accessToken}` },
  });
  return toThemeVersion(row);
}

export async function rollbackThemeApi(accessToken: string): Promise<ThemeVersion> {
  const row = await request<ApiTheme>("/api/v1/tenancy/theme/rollback", {
    method: "POST",
    headers: { Authorization: `Bearer ${accessToken}` },
  });
  return toThemeVersion(row);
}

export async function previewThemeApi(accessToken: string, version: number): Promise<string> {
  const data = await request<{ token: string }>(
    `/api/v1/tenancy/theme/preview/${version}`,
    { headers: { Authorization: `Bearer ${accessToken}` } },
  );
  return data.token;
}

export type KitchenStatus = "accepted" | "cancelled" | "ready" | "completed";

export type StaffOrderLine = {
  name: string;
  quantity: number;
  unitPrice: string;
  lineTotal: string;
  currency: string;
};

export type StaffOrderDetail = {
  id: string;
  status: string;
  total: string;
  currency: string;
  tableLabel: string | null;
  customerName: string | null;
  posOrderId: string | null;
  createdAt: string;
  lines: StaffOrderLine[];
};

type ApiStaffOrder = {
  id: string;
  status: string;
  total: string;
  currency: string;
  table_label: string | null;
  customer_name: string | null;
  pos_order_id: string | null;
  created_at: string;
  lines: {
    name: string;
    quantity: number;
    unit_price: string;
    line_total: string;
    currency: string;
  }[];
};

export async function getOrderApi(
  accessToken: string,
  orderId: string,
): Promise<StaffOrderDetail> {
  const row = await request<ApiStaffOrder>(`/api/v1/tenancy/orders/${encodeURIComponent(orderId)}`, {
    headers: { Authorization: `Bearer ${accessToken}` },
  });
  return {
    id: row.id,
    status: row.status,
    total: row.total,
    currency: row.currency,
    tableLabel: row.table_label,
    customerName: row.customer_name,
    posOrderId: row.pos_order_id,
    createdAt: row.created_at,
    lines: row.lines.map((line) => ({
      name: line.name,
      quantity: line.quantity,
      unitPrice: line.unit_price,
      lineTotal: line.line_total,
      currency: line.currency,
    })),
  };
}

export async function setOrderStatusApi(
  accessToken: string,
  orderId: string,
  status: KitchenStatus,
): Promise<void> {
  const response = await fetch(
    `${BASE}/api/v1/kitchen/orders/${encodeURIComponent(orderId)}`,
    {
      method: "PATCH",
      headers: {
        Authorization: `Bearer ${accessToken}`,
        "Content-Type": "application/json",
      },
      body: JSON.stringify({ status }),
    },
  );
  if (!response.ok) throw new AuthError("не удалось обновить статус заказа");
}
