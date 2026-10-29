"use client";

import { useEffect, useState } from "react";

import { Alert, LoadingState } from "../../components/Feedback";
import { MenuAdminTable } from "../../menu";
import type { AdminMenuItem, MenuAdminApi } from "../../menu/menuAdmin";
import { listMenuApi, listVenuesApi, updateMenuItemApi } from "../../lib/api";
import { useSession } from "../../lib/useSession";

export default function MenuPage() {
  const session = useSession();
  const [venueId, setVenueId] = useState("");
  const [items, setItems] = useState<AdminMenuItem[]>([]);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!session) return;
    let active = true;
    listVenuesApi(session.accessToken)
      .then((venues) => {
        if (active && venues[0]) setVenueId(venues[0].id);
      })
      .catch(() => active && setError("Не удалось загрузить точки."));
    return () => {
      active = false;
    };
  }, [session]);

  useEffect(() => {
    if (!session || !venueId) return;
    let active = true;
    listMenuApi(session.accessToken, venueId)
      .then((next) => active && setItems(next))
      .catch(() => active && setError("Не удалось загрузить меню."));
    return () => {
      active = false;
    };
  }, [session, venueId]);

  if (!session) return <LoadingState label="Загружаем меню…" />;
  if (!venueId) return error ? <Alert>{error}</Alert> : <LoadingState label="Загружаем точку…" />;

  const api: MenuAdminApi = {
    listItems: async () => items,
    updateItem: (posId, patch) =>
      updateMenuItemApi(session.accessToken, venueId, posId, patch),
  };

  return (
    <>
      {error ? <Alert>{error}</Alert> : null}
      <MenuAdminTable
        key={`${venueId}:${items.map((item) => item.id).join(",")}`}
        api={api}
        initialItems={items}
      />
    </>
  );
}
