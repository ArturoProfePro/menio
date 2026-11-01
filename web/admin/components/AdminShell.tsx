"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useState, type ReactNode } from "react";

import { ADMIN_COOKIE, clearSession } from "../lib/auth";
import { monthLabel, prettyTenant } from "../lib/format";
import { resetSessionSnapshot } from "../lib/sessionStore";
import { useSession } from "../lib/useSession";
import {
  IconArrow,
  IconBars,
  IconChart,
  IconClose,
  IconGrid,
  IconLogout,
  IconMenu,
  IconPalette,
  IconPlug,
  IconReceipt,
  IconScreen,
  IconWaiter,
} from "./AdminIcons";

const NAV = [
  {
    label: "Ресторан",
    items: [
      { href: "/venues", label: "Обзор", icon: IconGrid },
      { href: "/orders", label: "Заказы", icon: IconReceipt },
      { href: "/waiter", label: "Официант", icon: IconWaiter },
      { href: "/screen", label: "Экран готовности", icon: IconScreen },
      { href: "/menu", label: "Меню", icon: IconMenu },
      { href: "/analytics", label: "Аналитика", icon: IconChart },
    ],
  },
  {
    label: "Настройки",
    items: [
      { href: "/onboarding", label: "Подключение POS", icon: IconPlug },
      { href: "/theme", label: "Тема витрины", icon: IconPalette },
    ],
  },
];

const ALL_ITEMS = NAV.flatMap((group) => group.items);

function isActive(pathname: string, href: string): boolean {
  return pathname === href || pathname.startsWith(`${href}/`);
}

export function AdminShell({ children }: { children: ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const session = useSession();
  const [open, setOpen] = useState(false);
  const bare =
    pathname.startsWith("/login") ||
    pathname.startsWith("/screen") ||
    pathname.startsWith("/waiter");

  useEffect(() => {
    if (bare || session !== null) return;
    const timer = window.setTimeout(() => router.replace("/login"), 900);
    return () => window.clearTimeout(timer);
  }, [bare, router, session]);

  if (bare) return <>{children}</>;

  const tenant = prettyTenant(session?.tenantSlug);
  const current = ALL_ITEMS.find((item) => isActive(pathname, item.href));
  const initial = tenant.charAt(0).toUpperCase();

  function logout() {
    clearSession(window.localStorage);
    resetSessionSnapshot();
    document.cookie = `${ADMIN_COOKIE}=; path=/; Max-Age=0; SameSite=Lax`;
    router.replace("/login");
  }

  return (
    <div className="admin-shell">
      <aside className="admin-sidebar" data-open={open}>
        <div className="sidebar-head">
          <Link className="brand" href="/venues" onClick={() => setOpen(false)}>
            <span className="brand-mark">m</span>
            <span className="brand-text">
              <strong>menio</strong>
              <small>restaurant OS</small>
            </span>
          </Link>
          <button
            className="icon-button sidebar-close mobile-only"
            type="button"
            aria-label="Закрыть меню"
            onClick={() => setOpen(false)}
          >
            <IconClose />
          </button>
        </div>

        <div className="sidebar-tenant">
          <span className="tenant-avatar">{initial}</span>
          <span className="tenant-copy">
            <small>Ресторан</small>
            <strong>{tenant}</strong>
          </span>
          <span className="live-dot" title="Демо-режим" />
        </div>

        <nav className="sidebar-nav" aria-label="Разделы кабинета">
          {NAV.map((group) => (
            <div className="nav-group" key={group.label}>
              <p className="nav-label">{group.label}</p>
              {group.items.map((item) => {
                const Icon = item.icon;
                const active = isActive(pathname, item.href);
                return (
                  <Link
                    className="nav-link"
                    data-active={active}
                    aria-current={active ? "page" : undefined}
                    href={item.href}
                    key={item.href}
                    onClick={() => setOpen(false)}
                  >
                    <Icon className="nav-icon" />
                    <span>{item.label}</span>
                    {active ? <span className="nav-active-mark" /> : null}
                  </Link>
                );
              })}
            </div>
          ))}
        </nav>

        <div className="sidebar-foot">
          <div className="sidebar-note">
            <span className="live-dot" />
            <span>
              <strong>Демо-режим</strong>
              <small>mock POS · без реальных платежей</small>
            </span>
          </div>
          <button className="sidebar-logout" type="button" onClick={logout}>
            <IconLogout />
            Выйти
          </button>
        </div>
      </aside>

      {open ? (
        <button
          className="sidebar-scrim mobile-only"
          type="button"
          aria-label="Закрыть меню"
          onClick={() => setOpen(false)}
        />
      ) : null}

      <div className="admin-main">
        <header className="admin-topbar">
          <div className="topbar-left">
            <button
              className="icon-button mobile-only"
              type="button"
              aria-label="Открыть меню"
              aria-expanded={open}
              onClick={() => setOpen(true)}
            >
              <IconBars />
            </button>
            <div className="topbar-trail">
              <span>Кабинет</span>
              <span className="topbar-slash">/</span>
              <strong>{current?.label ?? "Обзор"}</strong>
            </div>
          </div>
          <div className="topbar-actions">
            <span className="topbar-date">{monthLabel()}</span>
            <span className="tenant-pill">
              <span className="tenant-pill-dot" />
              {tenant}
            </span>
            <button
              className="icon-button"
              type="button"
              aria-label="Выйти"
              title="Выйти"
              onClick={logout}
            >
              <IconLogout />
            </button>
          </div>
        </header>

        <main className="admin-content">{children}</main>
      </div>
    </div>
  );
}

export function QuickLink({
  href,
  title,
  hint,
}: {
  href: string;
  title: string;
  hint: string;
}) {
  return (
    <Link className="quick-link" href={href}>
      <span>
        <strong>{title}</strong>
        <small>{hint}</small>
      </span>
      <IconArrow className="quick-arrow" />
    </Link>
  );
}
