import { notFound } from "next/navigation";

import { GuestMenu } from "../../components/GuestMenu";
import { createMenuSource } from "../../lib/menu";
import { createTenantDirectory, resolveTenant, TenantNotFoundError } from "../../lib/tenant";

export const dynamic = "force-dynamic";

type PageProps = {
  params: Promise<{ slug: string }>;
};

export default async function GuestSlugPage({ params }: PageProps) {
  const { slug } = await params;

  const tenant = await resolveTenant({ slug }, createTenantDirectory()).catch((error: unknown) => {
    if (error instanceof TenantNotFoundError) return null;
    throw error;
  });

  if (tenant === null) notFound();

  const menu = await createMenuSource().getMenu(tenant);
  return <GuestMenu tenant={tenant} menu={menu} />;
}
