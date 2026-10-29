import { loadSession, type Session } from "./auth";

let cached: Session | null | undefined;
const listeners = new Set<() => void>();

export function getSessionSnapshot(): Session | null {
  if (cached === undefined) {
    cached = typeof window === "undefined" ? null : loadSession(window.localStorage);
  }
  return cached;
}

export function getServerSessionSnapshot(): null {
  return null;
}

export function subscribeSession(listener: () => void): () => void {
  listeners.add(listener);
  return () => {
    listeners.delete(listener);
  };
}

export function resetSessionSnapshot(): void {
  cached = undefined;
  for (const listener of listeners) listener();
}
