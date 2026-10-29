/**
 * Сессия кабинета. В D-01 это демо-API: реальный login уже есть в backend
 * (A-06), но HTTP-клиент к нему появится вместе с онбордингом.
 *
 * Cookie menio_admin — только маркер для middleware. Реальная проверка токена
 * остаётся на backend; httpOnly-cookie выставит серверный login handler.
 */

export type Credentials = {
  email: string;
  password: string;
};

export type Session = {
  accessToken: string;
  refreshToken: string;
  tenantIds: string[];
  tenantSlug?: string;
};

export interface AuthApi {
  login(credentials: Credentials): Promise<Session>;
}

export class AuthError extends Error {
  constructor(message = "неверный email или пароль") {
    super(message);
    this.name = "AuthError";
  }
}

export const SESSION_KEY = "menio:admin:session";
export const ADMIN_COOKIE = "menio_admin";

export interface StorageLike {
  getItem(key: string): string | null;
  setItem(key: string, value: string): void;
  removeItem(key: string): void;
}

function isSession(value: unknown): value is Session {
  if (typeof value !== "object" || value === null || Array.isArray(value)) return false;
  const record = value as Record<string, unknown>;
  return (
    typeof record.accessToken === "string" &&
    typeof record.refreshToken === "string" &&
    Array.isArray(record.tenantIds) &&
    record.tenantIds.every((id) => typeof id === "string") &&
    (record.tenantSlug === undefined || typeof record.tenantSlug === "string")
  );
}

export function saveSession(session: Session, storage: StorageLike): void {
  storage.setItem(SESSION_KEY, JSON.stringify(session));
}

export function loadSession(storage: StorageLike): Session | null {
  try {
    const raw = storage.getItem(SESSION_KEY);
    if (!raw) return null;
    const parsed: unknown = JSON.parse(raw);
    return isSession(parsed) ? parsed : null;
  } catch {
    return null;
  }
}

export function clearSession(storage: StorageLike): void {
  storage.removeItem(SESSION_KEY);
}

export function createDemoAuthApi(): AuthApi {
  return {
    async login({ email, password }) {
      if (!email.trim() || password !== "demo") {
        throw new AuthError();
      }
      return {
        accessToken: `demo-access-${email}`,
        refreshToken: "demo-refresh",
        tenantIds: ["t1", "t2"],
      };
    },
  };
}
