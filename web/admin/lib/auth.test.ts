import { describe, expect, it } from "vitest";

import {
  AuthError,
  clearSession,
  createDemoAuthApi,
  loadSession,
  SESSION_KEY,
  saveSession,
  type Session,
} from "./auth";
import { MemoryStorage } from "./testStorage";

const session: Session = {
  accessToken: "a",
  refreshToken: "r",
  tenantIds: ["t1", "t2"],
};

describe("admin auth", () => {
  it("логин принимает demo-пароль и возвращает сессию", async () => {
    const result = await createDemoAuthApi().login({
      email: "owner@arabica.test",
      password: "demo",
    });

    expect(result.tenantIds).toEqual(["t1", "t2"]);
    expect(result.accessToken).toContain("owner@arabica.test");
  });

  it("неверный пароль — AuthError", async () => {
    await expect(
      createDemoAuthApi().login({ email: "owner@arabica.test", password: "nope" }),
    ).rejects.toBeInstanceOf(AuthError);
  });

  it("сессия сохраняется, читается и очищается", () => {
    const storage = new MemoryStorage();
    saveSession(session, storage);

    expect(loadSession(storage)).toEqual(session);
    expect(storage.getItem(SESSION_KEY)).not.toBeNull();

    clearSession(storage);
    expect(loadSession(storage)).toBeNull();
  });

  it("битая сессия не ломает кабинет", () => {
    const storage = new MemoryStorage();
    storage.setItem(SESSION_KEY, "{bad");
    expect(loadSession(storage)).toBeNull();

    storage.setItem(SESSION_KEY, JSON.stringify({ accessToken: 1 }));
    expect(loadSession(storage)).toBeNull();
  });
});
