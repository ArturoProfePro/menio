"use client";

import { useEffect, useState } from "react";

import { listVenuesApi, onboardingApi } from "../../lib/api";
import { useSession } from "../../lib/useSession";
import { OnboardingWizard } from "../../onboarding";
import type { OnboardingApi } from "../../onboarding/onboarding";

export default function OnboardingPage() {
  const session = useSession();
  const [venueId, setVenueId] = useState("");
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

  if (!session) return <p>Загрузка…</p>;
  if (!venueId) return <p>{error ?? "Загрузка точки…"}</p>;

  const api: OnboardingApi = {
    connect: (input) => onboardingApi(session.accessToken, venueId, input),
  };
  return <OnboardingWizard api={api} />;
}
