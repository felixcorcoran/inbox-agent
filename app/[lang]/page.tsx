import Link from "next/link";

import { LanguageSwitch } from "@/components/language-switch";
import { defineCopy } from "@/lib/i18n/locale";
import { getCopy } from "@/lib/i18n/server";

const REPO = "https://github.com/felixcorcoran/inbox-agent";

const copy = defineCopy({
  es: {
    title: "La recepción de tu negocio, con la respuesta ya preparada.",
    lead: "Para peluquerías, estudios de uñas y negocios pequeños que contestan las mismas preguntas todo el día: la IA escribe la respuesta y propone la cita; una persona la aprueba.",
    tryDemo: "Probar la demo",
    signUp: "Crear cuenta",
    signIn: "Entrar",
    demoNote:
      "La demo no pide registro: crea una peluquería de prueba solo para ti, que se borra al día siguiente.",
    howTitle: "Cómo funciona",
    steps: [
      {
        title: "Un cliente escribe",
        text: "Desde el chat de tu web: precios, horarios, «¿tenéis hueco el jueves?».",
      },
      {
        title: "El asistente prepara la respuesta",
        text: "Con tus servicios, tu horario y tus notas. Si piden cita, propone una hora que esté libre de verdad.",
      },
      {
        title: "Tú decides",
        text: "La lees, la cambias si quieres y la envías. Nada sale ni se reserva sin tu aprobación.",
      },
    ],
    builtTitle: "Cómo está hecho",
    details: [
      "Next.js y React delante; FastAPI en Python detrás; PostgreSQL con pgvector.",
      "Cada negocio aislado con seguridad a nivel de fila, comprobado en cada tabla.",
      "El asistente solo puede leer: las citas se crean al aprobar, y la base de datos impide solapes.",
      "Precios u horas que no salen de tus datos marcan la respuesta para revisarla.",
      "Casi coste cero: planes gratuitos, y un tope diario para el único gasto, el modelo de la demo.",
    ],
    code: "El código y las decisiones de arquitectura, con su porqué, están en",
    footer: "Proyecto de portfolio de Félix Corcoran.",
  },
  en: {
    title: "Your business's front desk, with the reply already drafted.",
    lead: "For hair salons, nail studios and small businesses that answer the same questions all day: the AI writes the reply and proposes the appointment; a person approves it.",
    tryDemo: "Try the demo",
    signUp: "Create account",
    signIn: "Sign in",
    demoNote:
      "The demo needs no sign-up: it creates a sandbox salon just for you, deleted the next day. Its sample data is in Spanish.",
    howTitle: "How it works",
    steps: [
      {
        title: "A customer writes",
        text: "From the chat on your website: prices, hours, “do you have a slot on Thursday?”.",
      },
      {
        title: "The assistant drafts the reply",
        text: "From your services, your hours and your notes. If they ask for an appointment, it proposes a time that is really free.",
      },
      {
        title: "You decide",
        text: "Read it, change it if you like, and send it. Nothing goes out and nothing is booked without your approval.",
      },
    ],
    builtTitle: "How it is built",
    details: [
      "Next.js and React in front; FastAPI in Python behind; PostgreSQL with pgvector.",
      "Each business isolated with row-level security, checked on every table.",
      "The assistant can only read: appointments are made on approval, and the database prevents overlaps.",
      "Prices or times that do not come from your data flag the reply for review.",
      "Almost zero cost: free tiers, and a daily cap on the one expense, the demo's model.",
    ],
    code: "The code and the architecture decisions, with their reasons, are on",
    footer: "A portfolio project by Félix Corcoran.",
  },
});

export default async function Home() {
  const t = await getCopy(copy);
  return (
    <main className="mx-auto flex w-full max-w-3xl flex-1 flex-col gap-12 px-4 py-16">
      <header className="flex flex-col gap-5">
        <div className="flex items-center justify-between gap-4">
          <p className="text-sm font-semibold">inbox-agent</p>
          <LanguageSwitch />
        </div>
        <h1 className="text-4xl font-semibold tracking-tight text-balance">
          {t.title}
        </h1>
        <p className="text-lg text-muted">{t.lead}</p>
        <div className="flex flex-wrap gap-3">
          <Link
            href="/demo"
            className="inline-flex min-h-12 items-center rounded-lg bg-foreground px-5 font-medium text-background"
          >
            {t.tryDemo}
          </Link>
          <Link
            href="/registro"
            className="inline-flex min-h-12 items-center rounded-lg border border-line px-5 font-medium"
          >
            {t.signUp}
          </Link>
          <Link
            href="/entrar"
            className="inline-flex min-h-12 items-center px-2 underline"
          >
            {t.signIn}
          </Link>
        </div>
        <p className="text-sm text-muted">{t.demoNote}</p>
      </header>

      <section aria-labelledby="how" className="flex flex-col gap-4">
        <h2 id="how" className="text-xl font-semibold">
          {t.howTitle}
        </h2>
        <ol className="grid gap-4 sm:grid-cols-3">
          {t.steps.map((step, index) => (
            <li
              key={step.title}
              className="flex flex-col gap-2 rounded-lg border border-line p-4"
            >
              <span className="text-sm text-muted">{index + 1}</span>
              <h3 className="font-semibold">{step.title}</h3>
              <p className="text-sm text-muted">{step.text}</p>
            </li>
          ))}
        </ol>
      </section>

      <section aria-labelledby="built" className="flex flex-col gap-4">
        <h2 id="built" className="text-xl font-semibold">
          {t.builtTitle}
        </h2>
        <ul className="flex list-disc flex-col gap-2 pl-5 text-muted">
          {t.details.map((detail) => (
            <li key={detail}>{detail}</li>
          ))}
        </ul>
        <p>
          {t.code}{" "}
          <a href={REPO} className="underline">
            GitHub
          </a>
          .
        </p>
      </section>

      <footer className="border-t border-line pt-6 text-sm text-muted">
        {t.footer}
      </footer>
    </main>
  );
}
