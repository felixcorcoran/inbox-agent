"use client";

import { switchLocale, useLocale } from "@/lib/i18n/client";

/** Offers the other language, written in that language. */
export function LanguageSwitch({ className = "" }: { className?: string }) {
  const other = useLocale() === "es" ? "en" : "es";
  return (
    <button
      type="button"
      lang={other}
      onClick={() => switchLocale(other)}
      className={`min-h-11 shrink-0 text-sm link-quiet ${className}`}
    >
      {other === "en" ? "English" : "Español"}
    </button>
  );
}
