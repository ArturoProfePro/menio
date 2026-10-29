"use client";

import { useEffect, useState } from "react";

import {
  currentThemeApi,
  previewThemeApi,
  publishThemeApi,
  rollbackThemeApi,
  saveThemeDraftApi,
} from "../../lib/api";
import { useSession } from "../../lib/useSession";
import { ThemeEditor } from "../../theme";
import type { ThemeApi, ThemeVersion } from "../../theme/theme";

export default function ThemePage() {
  const session = useSession();
  const [version, setVersion] = useState<ThemeVersion | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!session) return;
    let active = true;
    currentThemeApi(session.accessToken)
      .then((next) => active && setVersion(next))
      .catch(() => active && setError("Тема ещё не опубликована."));
    return () => {
      active = false;
    };
  }, [session]);

  if (!session) return <p>Загрузка…</p>;

  const api: ThemeApi = {
    saveDraft: (draft) => saveThemeDraftApi(session.accessToken, draft),
    publish: (value) => publishThemeApi(session.accessToken, value),
    rollback: () => rollbackThemeApi(session.accessToken),
    previewLink: (value) => previewThemeApi(session.accessToken, value),
  };

  return (
    <>
      {error ? <p role="alert">{error}</p> : null}
      <ThemeEditor
        key={version?.id ?? "new"}
        api={api}
        initialVersions={version ? [version] : []}
      />
    </>
  );
}
