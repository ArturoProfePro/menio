import { headers } from "next/headers";
import { notFound } from "next/navigation";

import { GuestMenuInteractive } from "../components/GuestMenuInteractive";
import { loadGuest } from "../lib/load";
import { resolveTenantSlug } from "../lib/tenant";

export const dynamic = "force-dynamic";

export default async function GuestHomePage() {
  const host = (await headers()).get("host") ?? "";
  const slug = resolveTenantSlug(host);
  if (!slug) notFound();

  const guest = await loadGuest(slug);
  return (
    <GuestMenuInteractive
      tenantSlug={guest.slug}
      tenantName={guest.name}
      heroImage={guest.heroImage}
      heroTitle={guest.heroTitle}
      heroSubtitle={guest.heroSubtitle}
      venueId={guest.venueId}
      items={guest.items}
    />
  );
}
