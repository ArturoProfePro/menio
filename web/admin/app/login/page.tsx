"use client";

import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";

import { ADMIN_COOKIE, AuthError, createDemoAuthApi, saveSession } from "../../lib/auth";
import { resetSessionSnapshot } from "../../lib/sessionStore";

export default function LoginPage() {
  const router = useRouter();
  const [email, setEmail] = useState("owner@arabica.test");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [pending, setPending] = useState(false);

  async function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);
    setPending(true);

    try {
      const session = await createDemoAuthApi().login({ email, password });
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
      <p>Демо-пароль: demo</p>
    </main>
  );
}
