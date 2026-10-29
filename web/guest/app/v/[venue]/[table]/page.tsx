import { headers } from "next/headers";
import { notFound } from "next/navigation";

import { GuestMenu } from "../../../../components/GuestMenu";
import { createMenuSource } from "../../../../lib/menu";
import {
  createTenantDirectory,
  resolveTenant,
  TenantNotFoundError,
} from "../../../../lib/tenant";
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

  const host = (await headers()).get("host") ?? "";
  const tenant = await resolveTenant(
    { host, slug: route.venue },
    createTenantDirectory(),
  ).catch((error: unknown) => {
    if (error instanceof TenantNotFoundError) return null;
    throw error;
  });
  if (tenant === null) notFound();

  const menu = await createMenuSource().getMenu(tenant);

  return (
    <>
      <p data-table-label={route.table}>Стол {route.table}</p>
      <GuestMenu tenant={tenant} menu={menu} />
    </>
  );
}
