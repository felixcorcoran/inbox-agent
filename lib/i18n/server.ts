import "server-only";

import { lang } from "next/root-params";

import { DEFAULT_LOCALE, isLocale, type Locale } from "./locale";

export async function getLocale(): Promise<Locale> {
  const value = await lang();
  return isLocale(value) ? value : DEFAULT_LOCALE;
}

export async function getCopy<T>(copy: { es: T; en: T }): Promise<T> {
  return copy[await getLocale()];
}
