/**
 * The interface speaks Spanish and English (decisión 0018). The language is
 * not in the URL: the proxy picks it from a cookie or the browser and rewrites
 * to the hidden /[lang] segment, so every page can still be prerendered.
 */
export const LOCALES = ["es", "en"] as const;
export type Locale = (typeof LOCALES)[number];
export const DEFAULT_LOCALE: Locale = "es";
export const LOCALE_COOKIE = "lang";

/** Formats follow Spain for both: euros, 24-hour clock, day before month. */
export const INTL_TAG: Record<Locale, string> = { es: "es-ES", en: "en-GB" };

export function isLocale(value: unknown): value is Locale {
  return LOCALES.includes(value as Locale);
}

/** The cookie if it names a language; otherwise the browser's first match. */
export function pickLocale(
  cookie: string | undefined,
  acceptLanguage: string | null,
): Locale {
  if (isLocale(cookie)) return cookie;
  const wanted = (acceptLanguage ?? "")
    .split(",")
    .map((part) => {
      const [tag = "", ...params] = part.trim().toLowerCase().split(";");
      const q = params.find((p) => p.trim().startsWith("q="));
      return {
        language: tag.split("-")[0],
        q: q ? Number(q.split("=")[1]) : 1,
      };
    })
    .filter((entry) => entry.q > 0)
    .sort((a, b) => b.q - a.q);
  return wanted.map((entry) => entry.language).find(isLocale) ?? DEFAULT_LOCALE;
}

/**
 * A component's texts in both languages. Spanish sets the shape and English
 * must match it, so a text missing in one language does not compile.
 */
export function defineCopy<T>(copy: { es: T; en: NoInfer<T> }) {
  return copy;
}
