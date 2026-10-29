"use client";

import { useEffect, useState } from "react";

import { AnalyticsCards } from "../../analytics";
import type { AnalyticsSummary } from "../../analytics/analytics";
import { analyticsApi } from "../../lib/api";
import { useSession } from "../../lib/useSession";

export default function AnalyticsPage() {
  const session = useSession();
  const [summary, setSummary] = useState<AnalyticsSummary | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!session) return;
    let active = true;
    analyticsApi(session.accessToken, "2026-10-01", "2026-10-31")
      .then((next) => active && setSummary(next))
      .catch(() => active && setError("Не удалось загрузить аналитику."));
    return () => {
      active = false;
    };
  }, [session]);

  if (!session) return <p>Загрузка…</p>;
  if (!summary) return <p>{error ?? "Считаем…"}</p>;
  return <AnalyticsCards summary={summary} />;
}
