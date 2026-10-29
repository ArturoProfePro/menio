import type { Session } from "./auth";

export type Venue = {
  id: string;
  name: string;
  address: string;
};

export type Tenant = {
  id: string;
  name: string;
  venues: Venue[];
};

export const DEMO_TENANTS: Tenant[] = [
  {
    id: "t1",
    name: "Arabica",
    venues: [
      { id: "v1", name: "Arabica на Абая", address: "Алматы, пр. Абая, 1" },
      { id: "v2", name: "Arabica на Достык", address: "Алматы, пр. Достык, 10" },
    ],
  },
  {
    id: "t2",
    name: "Плов House",
    venues: [{ id: "v3", name: "Плов House", address: "Алматы, ул. Толе би, 5" }],
  },
];

export function tenantsForSession(
  session: Session,
  tenants: Tenant[] = DEMO_TENANTS,
): Tenant[] {
  const allowed = new Set(session.tenantIds);
  return tenants.filter((tenant) => allowed.has(tenant.id));
}

export function currentTenant(tenants: Tenant[], tenantId: string): Tenant | null {
  return tenants.find((tenant) => tenant.id === tenantId) ?? tenants[0] ?? null;
}

export function venuesForTenant(tenant: Tenant | null): Venue[] {
  return tenant?.venues ?? [];
}
