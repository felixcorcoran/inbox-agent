import { INTL_TAG, type Locale } from "@/lib/i18n/locale";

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

/** "10:00:00" or "10:00" to "10:00". */
export function hhmm(time: string): string {
  return time.slice(0, 5);
}

const WEEKDAYS = {
  es: [
    "Lunes",
    "Martes",
    "Miércoles",
    "Jueves",
    "Viernes",
    "Sábado",
    "Domingo",
  ],
  en: [
    "Monday",
    "Tuesday",
    "Wednesday",
    "Thursday",
    "Friday",
    "Saturday",
    "Sunday",
  ],
} as const;

const NO_PRICE = { es: "Precio a consultar", en: "Price on request" };
const NOW = { es: "ahora", en: "just now" };

function build(locale: Locale) {
  const tag = INTL_TAG[locale];
  const euros = new Intl.NumberFormat(tag, {
    style: "currency",
    currency: "EUR",
  });
  const relative = new Intl.RelativeTimeFormat(tag, { numeric: "auto" });
  const shortDate = new Intl.DateTimeFormat(tag, {
    day: "numeric",
    month: "short",
  });

  return {
    locale,
    /** "es-ES" or "en-GB", for the Intl formats a page builds itself. */
    tag,
    /** Monday first, as the API counts them (weekday 1 is Monday). */
    weekdays: WEEKDAYS[locale],
    price(cents: number | null | undefined): string {
      return cents == null ? NO_PRICE[locale] : euros.format(cents / 100);
    },
    /** "5 minutes ago", "yesterday", or a date for anything older than a week. */
    relativeTime(iso: string, now = Date.now()): string {
      const seconds = Math.round((new Date(iso).getTime() - now) / 1000);
      const abs = Math.abs(seconds);
      if (abs < 60) return NOW[locale];
      if (abs < 3600)
        return relative.format(Math.round(seconds / 60), "minute");
      if (abs < 86400)
        return relative.format(Math.round(seconds / 3600), "hour");
      if (abs < 7 * 86400)
        return relative.format(Math.round(seconds / 86400), "day");
      return shortDate.format(new Date(iso));
    },
  };
}

const cache = new Map<Locale, ReturnType<typeof build>>();

export function formatters(locale: Locale) {
  let found = cache.get(locale);
  if (!found) {
    found = build(locale);
    cache.set(locale, found);
  }
  return found;
}
