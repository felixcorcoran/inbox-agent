const euros = new Intl.NumberFormat("es-ES", {
  style: "currency",
  currency: "EUR",
});

export function formatPrice(cents: number | null | undefined): string {
  return cents == null ? "Precio a consultar" : euros.format(cents / 100);
}

export function formatDuration(minutes: number): string {
  const h = Math.floor(minutes / 60);
  const m = minutes % 60;
  if (h === 0) return `${m} min`;
  return m === 0 ? `${h} h` : `${h} h ${m} min`;
}

/** "18", "18,5" or "18.50" euros to cents; null if empty; NaN if not a price. */
export function parseEuros(value: string): number | null {
  const trimmed = value.trim().replace(",", ".");
  if (trimmed === "") return null;
  if (!/^\d{1,6}(\.\d{1,2})?$/.test(trimmed)) return Number.NaN;
  return Math.round(Number(trimmed) * 100);
}

export const WEEKDAYS = [
  "Lunes",
  "Martes",
  "Miércoles",
  "Jueves",
  "Viernes",
  "Sábado",
  "Domingo",
] as const;

/** "10:00:00" or "10:00" to "10:00". */
export function hhmm(time: string): string {
  return time.slice(0, 5);
}

const relative = new Intl.RelativeTimeFormat("es-ES", { numeric: "auto" });
const shortDate = new Intl.DateTimeFormat("es-ES", {
  day: "numeric",
  month: "short",
});

/** "hace 5 minutos", "ayer", or a date for anything older than a week. */
export function relativeTime(iso: string, now = Date.now()): string {
  const seconds = Math.round((new Date(iso).getTime() - now) / 1000);
  const abs = Math.abs(seconds);
  if (abs < 60) return "ahora";
  if (abs < 3600) return relative.format(Math.round(seconds / 60), "minute");
  if (abs < 86400) return relative.format(Math.round(seconds / 3600), "hour");
  if (abs < 7 * 86400)
    return relative.format(Math.round(seconds / 86400), "day");
  return shortDate.format(new Date(iso));
}
