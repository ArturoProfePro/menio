"use client";

import { useRouter } from "next/navigation";
import { useEffect, useState, useSyncExternalStore } from "react";

import { TenantSwitcher } from "../../components/TenantSwitcher";
import { ADMIN_COOKIE, clearSession } from "../../lib/auth";
import {
  getServerSessionSnapshot,
  getSessionSnapshot,
  resetSessionSnapshot,
  subscribeSession,
} from "../../lib/sessionStore";
import {
  currentTenant,
  tenantsForSession,
  venuesForTenant,
  type Tenant,
} from "../../lib/tenants";

export default function VenuesPage() {
  const router = useRouter();
  const session = useSyncExternalStore(
    subscribeSession,
    getSessionSnapshot,
    getServerSessionSnapshot,
  );
  const [selectedTenantId, setSelectedTenantId] = useState<string | null>(null);

  useEffect(() => {
    if (session === null && typeof window !== "undefined") {
      router.replace("/login");
    }
  }, [session, router]);

  const tenants: Tenant[] = session ? tenantsForSession(session) : [];
  const tenant = currentTenant(tenants, selectedTenantId ?? tenants[0]?.id ?? "");
  const venues = venuesForTenant(tenant);

  function logout() {
    clearSession(window.localStorage);
    resetSessionSnapshot();
    document.cookie = `${ADMIN_COOKIE}=; path=/; Max-Age=0; SameSite=Lax`;
    router.replace("/login");
  }

  return (
    <main>
      <h1>Точки</h1>
      {session === null ? (
        <p>Загрузка…</p>
      ) : (
        <>
          <TenantSwitcher
            tenants={tenants}
            value={tenant?.id ?? ""}
            onChange={setSelectedTenantId}
          />
          <p>
            Активный тенант: <strong>{tenant?.name ?? "—"}</strong>
          </p>
          <ul>
            {venues.map((venue) => (
              <li key={venue.id}>
                <h2>{venue.name}</h2>
                <p>{venue.address}</p>
              </li>
            ))}
          </ul>
          <button type="button" onClick={logout}>
            Выйти
          </button>
        </>
      )}
    </main>
  );
}
