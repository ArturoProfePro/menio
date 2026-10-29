"use client";

import { useRouter } from "next/navigation";
import { useEffect, useState, useSyncExternalStore } from "react";

import { listVenuesApi, type ApiVenue } from "../../lib/api";
import { ADMIN_COOKIE, clearSession } from "../../lib/auth";
import {
  getServerSessionSnapshot,
  getSessionSnapshot,
  resetSessionSnapshot,
  subscribeSession,
} from "../../lib/sessionStore";

export default function VenuesPage() {
  const router = useRouter();
  const session = useSyncExternalStore(
    subscribeSession,
    getSessionSnapshot,
    getServerSessionSnapshot,
  );
  const [venues, setVenues] = useState<ApiVenue[]>([]);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (session === null) {
      if (typeof window !== "undefined") router.replace("/login");
      return;
    }

    let active = true;
    listVenuesApi(session.accessToken)
      .then((items) => {
        if (active) setVenues(items);
      })
      .catch(() => {
        if (active) setError("Не удалось загрузить точки.");
      });

    return () => {
      active = false;
    };
  }, [session, router]);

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
          <p>
            Тенант: <strong>{session.tenantSlug ?? "—"}</strong>
          </p>
          <nav aria-label="Разделы кабинета">
            <a href="/menu">Меню</a> · <a href="/orders">История</a> ·{" "}
            <a href="/analytics">Аналитика</a> · <a href="/onboarding">Подключение POS</a> ·{" "}
            <a href="/theme">Тема</a>
          </nav>
          {error ? <p role="alert">{error}</p> : null}
          <ul>
            {venues.map((venue) => (
              <li key={venue.id}>
                <h2>{venue.name}</h2>
                <p>{venue.id}</p>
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
