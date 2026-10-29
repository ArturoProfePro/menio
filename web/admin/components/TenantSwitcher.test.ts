import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";

import { DEMO_TENANTS } from "../lib/tenants";
import { TenantSwitcher } from "./TenantSwitcher";

describe("TenantSwitcher", () => {
  it("рендерит доступные тенанты и выбранный", () => {
    const html = renderToStaticMarkup(
      createElement(TenantSwitcher, {
        tenants: DEMO_TENANTS,
        value: "t2",
        onChange: () => {},
      }),
    );

    expect(html).toContain("Arabica");
    expect(html).toContain("Плов House");
    expect(html).toContain('value="t2"');
    expect(html).toContain("<select");
  });
});
