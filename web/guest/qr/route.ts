/**
 * Валидация QR-маршрута /v/{venue}/{table}.
 *
 * venue — slug тенанта/точки или UUID, table — целое 1..99. Подмена table
 * в URL не проходит: «0», «100», «abc», «1/2» отсекаются до рендера.
 */

const VENUE = /^[a-z0-9][a-z0-9-]{1,63}$/;
const TABLE = /^[1-9][0-9]?$/;

export type QrRoute = {
  venue: string;
  table: string;
};

export class QrRouteError extends Error {
  readonly field: "venue" | "table";

  constructor(field: "venue" | "table") {
    super(`неверный QR-параметр: ${field}`);
    this.name = "QrRouteError";
    this.field = field;
  }
}

export function parseQrRoute(venue: string, table: string): QrRoute {
  const normalizedVenue = venue.trim().toLowerCase();
  const normalizedTable = table.trim();

  if (!VENUE.test(normalizedVenue)) throw new QrRouteError("venue");
  if (!TABLE.test(normalizedTable)) throw new QrRouteError("table");

  return { venue: normalizedVenue, table: normalizedTable };
}

export function buildQrPath(venue: string, table: string): string {
  const route = parseQrRoute(venue, table);
  return `/v/${encodeURIComponent(route.venue)}/${encodeURIComponent(route.table)}`;
}
