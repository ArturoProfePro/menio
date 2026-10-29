import { headers } from "next/headers";
import { notFound } from "next/navigation";

import { GuestMenu } from "../components/GuestMenu";
import { createMenuSource } from "../lib/menu";
import { createTenantDirectory, resolveTenant, TenantNotFoundError } from "../lib/tenant";

export const dynamic = "force-dynamic";

export default async function GuestHomePage() {
  const host = (await headers()).get("host") ?? "";

  const tenant = await resolveTenant({ host }, createTenantDirectory()).catch((error: unknown) => {
    if (error instanceof TenantNotFoundError) return null;
    throw error;
  });

  if (tenant === null) notFound();

  const menu = await createMenuSource().getMenu(tenant);
  return <GuestMenu tenant={tenant} menu={menu} />;
}
