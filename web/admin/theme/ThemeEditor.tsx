"use client";

import { useState } from "react";

import { Alert, EmptyState } from "../components/Feedback";
import { PageHeader } from "../components/PageHeader";
import { StatusBadge } from "../components/StatusBadge";
import { formatDateTime } from "../lib/format";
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
      <PageHeader
        eyebrow="Витрина"
        title="Тема"
        description="Оформление гостевого меню: токены, блоки и безопасный preview до публикации."
        actions={
          latest ? (
            <span className="badge badge-gold">версия v{latest.version}</span>
          ) : (
            <span className="badge badge-neutral">черновик</span>
          )
        }
      />

      <div className="theme-grid">
        <div className="card">
          <div className="card-head">
            <div>
              <h2>JSON темы</h2>
              <p>Токены и порядок блоков</p>
            </div>
            <span className="badge badge-neutral">draft</span>
          </div>
          <div className="card-body">
            <label className="field">
              <span>Содержимое темы</span>
              <textarea
                className="code-area"
                value={text}
                onChange={(event) => setText(event.target.value)}
                rows={12}
                spellCheck={false}
              />
            </label>

            <div className="theme-toolbar">
              <button className="btn btn-secondary" type="button" onClick={save}>
                Сохранить черновик
              </button>
              <button
                className="btn btn-primary"
                type="button"
                disabled={!latest}
                onClick={() => latest && void run(() => api.publish(latest.version))}
              >
                Опубликовать
              </button>
              <button
                className="btn btn-ghost"
                type="button"
                disabled={!canRollback(versions)}
                onClick={() => void run(() => api.rollback())}
              >
                Откатить
              </button>
              <button
                className="btn btn-secondary"
                type="button"
                disabled={!latest}
                onClick={() => void preview()}
              >
                Preview
              </button>
            </div>

            {error ? <Alert className="alert-inline">{error}</Alert> : null}

            {link ? (
              <a className="preview-link" href={link}>
                Открыть preview
                <span aria-hidden="true">→</span>
              </a>
            ) : null}
          </div>
        </div>

        <div className="card">
          <div className="card-head">
            <div>
              <h2>Версии</h2>
              <p>История публикаций</p>
            </div>
          </div>
          {versions.length === 0 ? (
            <EmptyState title="Версий пока нет" hint="Сохраните черновик и опубликуйте тему." />
          ) : (
            <div className="version-list">
              {versions.map((version) => (
                <div className="version-row" key={version.version} data-theme-version={version.version}>
                  <div>
                    <strong>v{version.version}</strong>
                    <small>{formatDateTime(version.createdAt)}</small>
                  </div>
                  <StatusBadge status={version.status} />
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </section>
  );
}

function previewUrl(baseUrl: string, token: string): string {
  return `${baseUrl.replace(/\/$/, "")}/preview/theme?token=${encodeURIComponent(token)}`;
}
