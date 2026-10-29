export function prettyTenant(slug?: string): string {
  if (!slug) return "Ресторан";
  return slug.charAt(0).toUpperCase() + slug.slice(1);
}

export function shortId(id: string, length = 8): string {
  return id.length > length ? id.slice(0, length) : id;
}

const dateTime = new Intl.DateTimeFormat("ru-RU", {
  day: "2-digit",
  month: "short",
  hour: "2-digit",
  minute: "2-digit",
  timeZone: "Asia/Almaty",
});

const monthOnly = new Intl.DateTimeFormat("ru-RU", {
  month: "long",
  year: "numeric",
  timeZone: "Asia/Almaty",
});

export function formatDateTime(value: string): string {
  const parsed = new Date(value);
  if (Number.isNaN(parsed.getTime())) return value;
  return dateTime.format(parsed);
}

export function monthLabel(value = new Date()): string {
  return monthOnly.format(value).replace(" г.", "");
}
