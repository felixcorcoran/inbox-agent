import type { Metadata } from "next";
import { Analytics } from "@vercel/analytics/next";

import { BRAND } from "@/lib/brand";
import { LocaleProvider } from "@/lib/i18n/client";
import { LOCALES, defineCopy } from "@/lib/i18n/locale";
import { getCopy, getLocale } from "@/lib/i18n/server";

import "./globals.css";
import { Providers } from "./providers";

const copy = defineCopy({
  es: {
    title: "inbox-agent · Recepción con IA para pequeños negocios",
    description:
      "Recepción con IA para pequeños negocios: la IA prepara la respuesta, una persona la aprueba.",
    image:
      "Una conversación en la bandeja: el cliente pregunta por un hueco y el asistente propone una cita que espera aprobación.",
    ogLocale: "es_ES",
  },
  en: {
    title: "inbox-agent · An AI front desk for small businesses",
    description:
      "An AI front desk for small businesses: the AI drafts the reply, a person approves it.",
    image:
      "A conversation in the inbox: the customer asks for a slot and the assistant proposes an appointment that waits for approval.",
    ogLocale: "en_GB",
  },
});

// Links shared on social networks and chats need absolute addresses.
const origin = process.env.VERCEL_PROJECT_PRODUCTION_URL
  ? `https://${process.env.VERCEL_PROJECT_PRODUCTION_URL}`
  : "http://localhost:3000";

export function generateStaticParams() {
  return LOCALES.map((lang) => ({ lang }));
}

export async function generateMetadata(): Promise<Metadata> {
  const locale = await getLocale();
  const t = await getCopy(copy);
  const image = {
    url: `/og-${locale}.png`,
    width: 1200,
    height: 630,
    alt: t.image,
  };
  return {
    metadataBase: new URL(origin),
    title: { default: t.title, template: `%s · ${BRAND}` },
    description: t.description,
    openGraph: {
      type: "website",
      siteName: BRAND,
      title: t.title,
      description: t.description,
      locale: t.ogLocale,
      url: "/",
      images: [image],
    },
    twitter: {
      card: "summary_large_image",
      title: t.title,
      description: t.description,
      images: [image],
    },
  };
}

export default async function RootLayout({ children }: LayoutProps<"/[lang]">) {
  const locale = await getLocale();
  return (
    <html lang={locale} className="h-full antialiased">
      <body className="flex min-h-full flex-col">
        <LocaleProvider locale={locale}>
          <Providers>{children}</Providers>
        </LocaleProvider>
        <Analytics />
      </body>
    </html>
  );
}
