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
    <main>
      <h1>Вход в кабинет</h1>
      <form onSubmit={onSubmit} aria-describedby={error ? "login-error" : undefined}>
        <label>
          Тенант
          <input
            value={tenantSlug}
            onChange={(event) => setTenantSlug(event.target.value)}
            autoComplete="organization"
            required
          />
        </label>
        <label>
          Email
          <input
            type="email"
            value={email}
            onChange={(event) => setEmail(event.target.value)}
            autoComplete="username"
            required
          />
        </label>
        <label>
          Пароль
          <input
            type="password"
            value={password}
            onChange={(event) => setPassword(event.target.value)}
            autoComplete="current-password"
            required
          />
        </label>
        <button type="submit" disabled={pending}>
          {pending ? "Входим…" : "Войти"}
        </button>
      </form>
      {error ? (
        <p id="login-error" role="alert">
          {error}
        </p>
      ) : null}
      <p>Демо: тенант aurum, owner@aurum.test / demo</p>
    </main>
  );
}
