"use client";

import { createContext, useContext, type ReactNode } from "react";

import { formatters } from "@/lib/format";

import { DEFAULT_LOCALE, LOCALE_COOKIE, type Locale } from "./locale";

const LocaleContext = createContext<Locale>(DEFAULT_LOCALE);

export function LocaleProvider({
  locale,
  children,
}: {
  locale: Locale;
  children: ReactNode;
}) {
  return <LocaleContext value={locale}>{children}</LocaleContext>;
}

export function useLocale(): Locale {
  return useContext(LocaleContext);
}

/** This component's texts in the current language. */
export function useCopy<T>(copy: { es: T; en: T }): T {
  return copy[useLocale()];
}

/** Prices, dates and weekdays in the current language. */
export function useFormat() {
  return formatters(useLocale());
}

/** Remembers the choice for a year and reloads the page in that language. */
export function switchLocale(locale: Locale) {
  document.cookie = `${LOCALE_COOKIE}=${locale}; path=/; max-age=31536000; samesite=lax`;
  window.location.reload();
}
