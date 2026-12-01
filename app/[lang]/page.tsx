import Link from "next/link";

import { Brand } from "@/components/brand";
import { LanguageSwitch } from "@/components/language-switch";
import { defineCopy } from "@/lib/i18n/locale";
import { getCopy } from "@/lib/i18n/server";

const REPO = "https://github.com/felixcorcoran/inbox-agent";

const copy = defineCopy({
  es: {
    signIn: "Entrar",
    title: "Tu recepción contesta. Tú das el visto bueno.",
    lead: "Para negocios pequeños que contestan las mismas preguntas todo el día. El asistente prepara cada respuesta con tus precios, tu horario y tus huecos libres, y tú decides si se envía.",
    tryDemo: "Probar la demo",
    signUp: "Crear cuenta",
    demoNote:
      "La demo no pide registro: crea un negocio de prueba solo para ti, que se borra al día siguiente.",
    sheet: {
      label: "Ejemplo de conversación en la bandeja",
      inbox: "Bandeja",
      customer: "Cliente",
      question: "¿Tenéis hueco el jueves por la tarde?",
      draftLabel: "Borrador del asistente",
      draft:
        "¡Hola! El jueves a las 17:00 tenemos un hueco libre. ¿Te lo reservamos?",
      booking: "Al aprobar se reserva la cita del jueves a las 17:00.",
      approve: "Aprobar y enviar",
      stamp: "Aprobado",
    },
    howTitle: "Cómo funciona",
    steps: [
      {
        title: "Un cliente escribe",
        text: "Desde el chat de tu web, a cualquier hora.",
      },
      {
        title: "El asistente prepara la respuesta",
        text: "Con tus servicios, tu horario y tus notas. Si piden cita, propone una hora libre de verdad.",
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
    signIn: "Sign in",
    title: "Your front desk drafts the reply. You give the nod.",
    lead: "For small businesses that answer the same questions all day. The assistant drafts each reply from your prices, your hours and your free slots, and you decide whether it goes out.",
    tryDemo: "Try the demo",
    signUp: "Create account",
    demoNote:
      "The demo needs no sign-up: it creates a sandbox business just for you, deleted the next day. Its sample data is in Spanish.",
    sheet: {
      label: "An example conversation in the inbox",
      inbox: "Inbox",
      customer: "Customer",
      question: "Do you have anything free on Thursday afternoon?",
      draftLabel: "Drafted by the assistant",
      draft:
        "Hi! We have a free slot on Thursday at 17:00. Shall we book it for you?",
      booking: "On approval, Thursday at 17:00 is booked.",
      approve: "Approve and send",
      stamp: "Approved",
    },
    howTitle: "How it works",
    steps: [
      {
        title: "A customer writes",
        text: "From the chat on your website, at any hour.",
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
    <div className="flex flex-1 flex-col">
      <header className="mx-auto flex w-full max-w-6xl items-center gap-4 px-4 py-4 sm:px-6">
        <Brand />
        <div className="ml-auto flex items-center gap-4">
          <LanguageSwitch />
          <Link
            href="/entrar"
            className="inline-flex min-h-11 items-center text-sm link"
          >
            {t.signIn}
          </Link>
        </div>
      </header>

      <main className="flex flex-1 flex-col">
        <section className="mx-auto grid w-full max-w-6xl items-center gap-12 px-4 pt-8 pb-16 sm:px-6 lg:grid-cols-[1.1fr_1fr] lg:pt-16 lg:pb-24">
          <div className="flex flex-col gap-6">
            <h1 className="text-5xl leading-[0.95] [font-stretch:75%] sm:text-6xl lg:text-7xl">
              {t.title}
            </h1>
            <p className="max-w-[36rem] text-lg text-muted">{t.lead}</p>
            <div className="flex flex-wrap gap-3">
              <Link
                href="/demo"
                className="inline-flex min-h-12 items-center rounded-lg bg-accent px-6 font-semibold text-accent-ink hover:opacity-90"
              >
                {t.tryDemo}
              </Link>
              <Link
                href="/registro"
                className="inline-flex min-h-12 items-center rounded-lg border border-line px-6 font-semibold hover:bg-surface"
              >
                {t.signUp}
              </Link>
            </div>
            <p className="max-w-[36rem] text-sm text-muted">{t.demoNote}</p>
          </div>

          <Sheet t={t.sheet} />
        </section>

        <section
          aria-labelledby="how"
          className="border-y border-line bg-surface"
        >
          <div className="mx-auto w-full max-w-6xl px-4 py-14 sm:px-6">
            <h2 id="how" className="text-3xl">
              {t.howTitle}
            </h2>
            <ol className="mt-8 grid gap-8 sm:grid-cols-3">
              {t.steps.map((step, index) => (
                <li key={step.title} className="flex flex-col gap-2">
                  <span
                    aria-hidden
                    className="text-5xl leading-none font-bold text-accent [font-stretch:75%]"
                  >
                    {index + 1}
                  </span>
                  <h3 className="text-lg font-semibold">{step.title}</h3>
                  <p className="text-muted">{step.text}</p>
                </li>
              ))}
            </ol>
          </div>
        </section>

        <section
          aria-labelledby="built"
          className="mx-auto grid w-full max-w-6xl gap-6 px-4 py-14 sm:px-6 lg:grid-cols-[1fr_2fr]"
        >
          <h2 id="built" className="text-3xl">
            {t.builtTitle}
          </h2>
          <div className="flex flex-col gap-4">
            <ul className="flex list-disc flex-col gap-2 pl-5 text-muted marker:text-accent">
              {t.details.map((detail) => (
                <li key={detail}>{detail}</li>
              ))}
            </ul>
            <p>
              {t.code}{" "}
              <a href={REPO} className="link">
                GitHub
              </a>
              .
            </p>
          </div>
        </section>
      </main>

      <footer className="border-t border-line">
        <div className="mx-auto w-full max-w-6xl px-4 py-6 text-sm text-muted sm:px-6">
          {t.footer}
        </div>
      </footer>
    </div>
  );
}

/** The product in one picture: a question, the assistant's draft, the approval. */
function Sheet({ t }: { t: (typeof copy)["es"]["sheet"] }) {
  return (
    <figure
      aria-label={t.label}
      className="relative rounded-2xl border border-line bg-background p-5 shadow-[0_30px_60px_-36px_rgb(28_35_32/0.5)] sm:p-7"
    >
      <p className="text-sm font-semibold text-muted">{t.inbox}</p>

      <div className="mt-4 max-w-[80%] rounded-2xl rounded-tl-sm bg-surface px-4 py-3">
        <p className="text-xs font-semibold text-muted">{t.customer}</p>
        <p>{t.question}</p>
      </div>

      <div className="mt-5 ml-auto flex max-w-[92%] flex-col gap-3 rounded-2xl rounded-tr-sm border border-line bg-surface p-4">
        <p className="text-xs font-semibold text-muted">{t.draftLabel}</p>
        <p className="text-lg leading-relaxed">
          <span className="highlight sweep">{t.draft}</span>
        </p>
        <p className="text-sm text-muted">{t.booking}</p>
        <span
          aria-hidden
          className="inline-flex min-h-11 w-fit items-center rounded-lg bg-accent px-4 text-sm font-semibold text-accent-ink"
        >
          {t.approve}
        </span>
      </div>

      <span className="stamp absolute right-5 bottom-7 rotate-[-8deg] rounded-md border-[3px] border-ok bg-background px-3 py-1 text-xl font-bold text-ok [font-stretch:75%] sm:right-7">
        {t.stamp}
      </span>
    </figure>
  );
}
