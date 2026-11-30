import type { Metadata } from "next";

import { LocaleProvider } from "@/lib/i18n/client";
import { LOCALES, defineCopy } from "@/lib/i18n/locale";
import { getCopy, getLocale } from "@/lib/i18n/server";

import "./globals.css";
import { Providers } from "./providers";

const copy = defineCopy({
  es: {
    description:
      "Recepción con IA para pequeños negocios: la IA prepara la respuesta, una persona la aprueba.",
  },
  en: {
    description:
      "An AI front desk for small businesses: the AI drafts the reply, a person approves it.",
  },
});

export function generateStaticParams() {
  return LOCALES.map((lang) => ({ lang }));
}

export async function generateMetadata(): Promise<Metadata> {
  const t = await getCopy(copy);
  return { title: "inbox-agent", description: t.description };
}

export default async function RootLayout({ children }: LayoutProps<"/[lang]">) {
  const locale = await getLocale();
  return (
    <html lang={locale} className="h-full antialiased">
      <body className="flex min-h-full flex-col">
        <LocaleProvider locale={locale}>
          <Providers>{children}</Providers>
        </LocaleProvider>
      </body>
    </html>
  );
}
