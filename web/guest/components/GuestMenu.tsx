import type { GuestMenu as GuestMenuData } from "../lib/menu";
import type { Tenant } from "../lib/tenant";

export type GuestMenuProps = {
  tenant: Tenant;
  menu: GuestMenuData;
};

/**
 * Чистый серверный компонент: ни "use client", ни хуков, ни обработчиков.
 * Меню приходит готовым HTML с SSR, гидратации для него не требуется.
 */
export function GuestMenu({ tenant, menu }: GuestMenuProps) {
  return (
    <main>
      <header>
        <h1>{tenant.name}</h1>
        <p>Меню заведения</p>
      </header>

      {menu.items.length === 0 ? (
        <p>Меню пока пустое</p>
      ) : (
        <ul>
          {menu.items.map((item) => (
            <li key={item.posId}>
              <h2>{item.name}</h2>
              {item.description ? <p>{item.description}</p> : null}
              <p>
                {item.price} {item.currency}
              </p>
            </li>
          ))}
        </ul>
      )}
    </main>
  );
}
