/**
 * Канарейка: 5% тенантов по hash(id), раскатка 24 часа → все.
 * Детерминированно: один и тот же tenant_id всегда в одной группе.
 */
export function isCanary(tenantId: string, percent = 5): boolean {
  if (percent <= 0) return false;
  if (percent >= 100) return true;

  let hash = 0x811c9dc5;
  for (const char of tenantId) {
    hash ^= char.codePointAt(0) ?? 0;
    hash = Math.imul(hash, 0x01000193);
  }
  return (hash >>> 0) % 100 < percent;
}
