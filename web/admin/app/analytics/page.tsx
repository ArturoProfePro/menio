"use client";

import { useEffect, useState } from "react";

import { AnalyticsCards } from "../../analytics";
import type { AnalyticsSummary } from "../../analytics/analytics";
import { Alert, LoadingState } from "../../components/Feedback";
import { analyticsApi } from "../../lib/api";
import { currentMonthRange } from "../../lib/dates";
import { monthLabel } from "../../lib/format";
import { useSession } from "../../lib/useSession";

export default function AnalyticsPage() {
  const session = useSession();
  const [summary, setSummary] = useState<AnalyticsSummary | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!session) return;
    let active = true;
    const range = currentMonthRange();
    analyticsApi(session.accessToken, range.dateFrom, range.dateTo)
      .then((next) => active && setSummary(next))
      .catch(() => active && setError("Не удалось загрузить аналитику."));
    return () => {
      active = false;
    };
  }, [session]);

  if (!session) return <LoadingState label="Считаем выручку…" />;
  if (!summary) return error ? <Alert>{error}</Alert> : <LoadingState label="Считаем…" />;
  return <AnalyticsCards summary={summary} period={monthLabel()} />;
}
