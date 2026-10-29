import { MenuCategory } from "./MenuCategory";
import type { MenuCatalog as MenuCatalogData } from "./schema";

export function MenuCatalog({ menu }: { menu: MenuCatalogData }) {
  return (
    <div data-block="menu-catalog">
      {menu.categories.length === 0 ? (
        <p>Меню пока пустое</p>
      ) : (
        menu.categories.map((category) => <MenuCategory key={category.id} category={category} />)
      )}
    </div>
  );
}
