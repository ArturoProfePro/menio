"use client";

import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";

import { loginApi } from "../../lib/api";
import { ADMIN_COOKIE, AuthError, saveSession } from "../../lib/auth";
import { resetSessionSnapshot } from "../../lib/sessionStore";

export default function LoginPage() {
  const router = useRouter();
  const [tenantSlug, setTenantSlug] = useState("aurum");
  const [email, setEmail] = useState("owner@aurum.test");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [pending, setPending] = useState(false);

  async function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);
    setPending(true);

    try {
      const session = await loginApi(tenantSlug, email, password);
      saveSession(session, window.localStorage);
      resetSessionSnapshot();
      document.cookie = `${ADMIN_COOKIE}=1; path=/; SameSite=Lax`;
      router.push("/venues");
    } catch (caught) {
      setError(caught instanceof AuthError ? caught.message : "не удалось войти");
    } finally {
      setPending(false);
    }
  }

  return (
    <main className="login-page">
      <div className="login-brand">
        <div className="login-brand-top">
          <span className="brand">
            <span className="brand-mark">m</span>
            <span className="brand-text">
              <strong>menio</strong>
              <small>restaurant OS</small>
            </span>
          </span>
          <span className="login-badge">
            <span className="live-dot" />
            demo stand
          </span>
        </div>

        <div className="login-brand-copy">
          <p className="login-kicker">Aurum · Алматы</p>
          <h1 className="login-title">
            Спокойный
            <br />
            <em>контроль</em> зала
          </h1>
          <p className="login-lead">
            Заказы с QR-столов, живое меню из POS и выручка — в одном тихом
            рабочем пространстве. Без шума и лишних кликов.
          </p>
          <ul className="login-points">
            <li className="login-point">
              <span className="login-point-mark">01</span>
              Заказ гостя сразу уходит на кухню
            </li>
            <li className="login-point">
              <span className="login-point-mark">02</span>
              Меню, стоп-лист и цены — в одном месте
            </li>
            <li className="login-point">
              <span className="login-point-mark">03</span>
              Выручка и средний чек без ручных отчётов
            </li>
          </ul>
        </div>

        <div className="login-brand-foot">
          <span>menio © 2026</span>
          <span>guest → POS → kitchen</span>
        </div>
      </div>

      <section className="login-panel">
        <div className="login-card">
          <div className="login-mark">m</div>
          <h1>Вход в кабинет</h1>
          <p className="login-card-sub">
            Управление рестораном, меню и заказами. Войдите под демо-тенантом
            Aurum.
          </p>

          <form
            className="login-form"
            onSubmit={onSubmit}
            aria-describedby={error ? "login-error" : undefined}
          >
            <label className="field">
              <span>Тенант</span>
              <input
                value={tenantSlug}
                onChange={(event) => setTenantSlug(event.target.value)}
                autoComplete="organization"
                required
              />
            </label>
            <label className="field">
              <span>Email</span>
              <input
                type="email"
                value={email}
                onChange={(event) => setEmail(event.target.value)}
                autoComplete="username"
                required
              />
            </label>
            <label className="field">
              <span>Пароль</span>
              <input
                type="password"
                value={password}
                onChange={(event) => setPassword(event.target.value)}
                autoComplete="current-password"
                required
              />
            </label>
            <button className="btn btn-primary" type="submit" disabled={pending}>
              {pending ? "Входим…" : "Войти"}
            </button>
          </form>

          {error ? (
            <div className="alert" id="login-error" role="alert">
              <span className="alert-mark">!</span>
              <div>{error}</div>
            </div>
          ) : null}

          <div className="login-demo">
            <span>Демо-доступ</span>
            <code>aurum · owner@aurum.test / demo</code>
          </div>
          <p className="login-legal">
            Демо-стенд: заказы и оплата не проводятся. Реальные ключи POS не
            используются.
          </p>
        </div>
      </section>
    </main>
  );
}
