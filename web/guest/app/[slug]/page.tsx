import { notFound } from "next/navigation";

import { GuestMenuInteractive } from "../../components/GuestMenuInteractive";
import { loadGuest } from "../../lib/load";

export const dynamic = "force-dynamic";

type PageProps = {
  params: Promise<{ slug: string }>;
};

export default async function GuestSlugPage({ params }: PageProps) {
  const { slug } = await params;
  const guest = await loadGuest(slug).catch(() => null);
  if (guest === null) notFound();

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
