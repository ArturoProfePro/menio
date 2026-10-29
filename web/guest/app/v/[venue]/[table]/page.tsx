import { notFound } from "next/navigation";

import { GuestMenuInteractive } from "../../../../components/GuestMenuInteractive";
import { loadGuest } from "../../../../lib/load";
import { parseQrRoute, QrRouteError, type QrRoute } from "../../../../qr/route";

export const dynamic = "force-dynamic";

type PageProps = {
  params: Promise<{ venue: string; table: string }>;
};

function parseOrNull(venue: string, table: string): QrRoute | null {
  try {
    return parseQrRoute(venue, table);
  } catch (error) {
    if (error instanceof QrRouteError) return null;
    throw error;
  }
}

export default async function QrTablePage({ params }: PageProps) {
  const { venue, table } = await params;
  const route = parseOrNull(venue, table);
  if (route === null) notFound();

  const guest = await loadGuest(route.venue).catch(() => null);
  if (guest === null) notFound();

  return (
    <GuestMenuInteractive
      tenantSlug={guest.slug}
      tenantName={guest.name}
      heroImage={guest.heroImage}
      heroTitle={guest.heroTitle}
      heroSubtitle={guest.heroSubtitle}
      venueId={guest.venueId}
      tableLabel={route.table}
      items={guest.items}
    />
  );
}
