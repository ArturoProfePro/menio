"use client";

import { useState } from "react";

import {
  canRollback,
  parseDraftText,
  type ThemeApi,
  type ThemeVersion,
} from "./theme";

export function ThemeEditor({
  api,
  initialVersions,
}: {
  api: ThemeApi;
  initialVersions: ThemeVersion[];
}) {
  const [text, setText] = useState(
    JSON.stringify(
      { tokens: { "color.bg": "#0f0e0c" }, blocks: { sections: ["hero", "menu"] } },
      null,
      2,
    ),
  );
  const [versions, setVersions] = useState(initialVersions);
  const [error, setError] = useState<string | null>(null);
  const [link, setLink] = useState<string | null>(null);

  const latest = versions[0] ?? null;

  async function run(action: () => Promise<ThemeVersion>) {
    setError(null);
    try {
      const updated = await action();
      setVersions((current) => [updated, ...current.filter((v) => v.version !== updated.version)]);
    } catch {
      setError("Не удалось сохранить тему. Попробуйте ещё раз.");
    }
  }

  function save() {
    const parsed = parseDraftText(text);
    if (!parsed.ok) {
      setError(parsed.error);
      return;
    }
    void run(() => api.saveDraft(parsed.draft));
  }

  async function preview() {
    if (!latest) return;
    setError(null);
    try {
      const token = await api.previewLink(latest.version);
      setLink(previewUrl(window.location.origin, token));
    } catch {
      setError("Не удалось получить preview-ссылку.");
    }
  }

  return (
    <section>
      <h1>Тема</h1>
      <label>
        JSON темы
        <textarea value={text} onChange={(event) => setText(event.target.value)} rows={12} />
      </label>

      <button type="button" onClick={save}>
        Сохранить черновик
      </button>
      <button
        type="button"
        disabled={!latest}
        onClick={() => latest && void run(() => api.publish(latest.version))}
      >
        Опубликовать
      </button>
      <button
        type="button"
        disabled={!canRollback(versions)}
        onClick={() => void run(() => api.rollback())}
      >
        Откатить
      </button>
      <button type="button" disabled={!latest} onClick={() => void preview()}>
        Preview
      </button>

      {error ? <p role="alert">{error}</p> : null}
      {link ? (
        <p>
          <a href={link}>Открыть preview</a>
        </p>
      ) : null}

      <ul>
        {versions.map((version) => (
          <li key={version.version} data-theme-version={version.version}>
            v{version.version} — {version.status}
          </li>
        ))}
      </ul>
    </section>
  );
}

function previewUrl(baseUrl: string, token: string): string {
  return `${baseUrl.replace(/\/$/, "")}/preview/theme?token=${encodeURIComponent(token)}`;
}
