import Link from "next/link";

import { Brand } from "@/components/brand";
import { LanguageSwitch } from "@/components/language-switch";
import { defineCopy } from "@/lib/i18n/locale";
import { getCopy } from "@/lib/i18n/server";

const REPO = "https://github.com/felixcorcoran/inbox-agent";

const copy = defineCopy({
  es: {
    signIn: "Entrar",
    title: "Tu recepción contesta al momento, también de noche.",
    lead: "Para negocios pequeños que contestan las mismas preguntas todo el día. El asistente responde con tus precios, tu horario y tus huecos libres, y reserva la cita cuando el cliente elige hora. A ti solo te llega lo que necesita una persona.",
    tryDemo: "Probar la demo",
    signUp: "Crear cuenta",
    demoNote:
      "La demo no pide registro: crea un negocio de prueba solo para ti, que se borra al día siguiente.",
    sheet: {
      label: "Ejemplo de conversación en la bandeja",
      inbox: "Bandeja",
      customer: "Cliente",
      question: "¿Tenéis hueco el jueves por la tarde para un corte?",
      assistant: "Asistente · al momento",
      offer:
        "¡Hola! El jueves tenemos libre a las 17:00 y a las 18:30. ¿Cuál te va mejor?",
      choice: "A las 17:00",
      booked: "Hecho: corte el jueves a las 17:00. ¡Te esperamos!",
      stamp: "Reservada",
    },
    howTitle: "Cómo funciona",
    steps: [
      {
        title: "Un cliente escribe",
        text: "Desde el chat de tu web, a cualquier hora.",
      },
      {
        title: "El asistente responde al momento",
        text: "Con tus servicios, tu horario y tus notas. Si piden cita, pregunta el servicio, ofrece horas libres de verdad y reserva la que elige el cliente.",
      },
      {
        title: "Tú, solo cuando hace falta",
        text: "Si duda, si algo no sale de tus datos o si hay que cambiar una cita, te lo deja a ti. Y si prefieres revisarlo todo antes de enviar, se activa en los ajustes.",
      },
    ],
    builtTitle: "Cómo está hecho",
    details: [
      [
        "Next.js y FastAPI",
        "React delante, Python detrás y PostgreSQL con pgvector.",
      ],
      [
        "Cada negocio, aislado",
        "Seguridad a nivel de fila en la base de datos, comprobada en cada tabla.",
      ],
      [
        "Citas que no se pisan",
        "Antes de reservar se vuelve a comprobar el hueco, y la base de datos impide que dos citas se solapen.",
      ],
      [
        "Nada inventado",
        "Una respuesta con un precio o una hora que no sale de tus datos no se envía: espera a que la revises.",
      ],
      [
        "Casi coste cero",
        "Planes gratuitos, y un tope diario para el único gasto: el modelo de la demo.",
      ],
    ] as [string, string][],
    code: "Ver el código y las decisiones en GitHub",
    footer: "Proyecto de portfolio de Félix Corcoran.",
  },
  en: {
    signIn: "Sign in",
    title: "Your front desk answers right away, even at night.",
    lead: "For small businesses that answer the same questions all day. The assistant replies from your prices, your hours and your free slots, and books the appointment once the customer picks a time. Only what needs a person comes to you.",
    tryDemo: "Try the demo",
    signUp: "Create account",
    demoNote:
      "The demo needs no sign-up: it creates a sandbox business just for you, deleted the next day. Its sample data is in Spanish.",
    sheet: {
      label: "An example conversation in the inbox",
      inbox: "Inbox",
      customer: "Customer",
      question:
        "Do you have anything free on Thursday afternoon for a haircut?",
      assistant: "Assistant · right away",
      offer:
        "Hi! On Thursday we have 17:00 and 18:30 free. Which suits you best?",
      choice: "17:00, please",
      booked: "Done: a haircut on Thursday at 17:00. See you then!",
      stamp: "Booked",
    },
    howTitle: "How it works",
    steps: [
      {
        title: "A customer writes",
        text: "From the chat on your website, at any hour.",
      },
      {
        title: "The assistant replies right away",
        text: "From your services, your hours and your notes. If they want an appointment, it asks which service, offers times that are really free and books the one the customer picks.",
      },
      {
        title: "You, only when it matters",
        text: "When it is unsure, when something is not in your data or when an appointment needs changing, it leaves it to you. If you would rather check every reply first, turn that on in the settings.",
      },
    ],
    builtTitle: "How it is built",
    details: [
      [
        "Next.js and FastAPI",
        "React in front, Python behind and PostgreSQL with pgvector.",
      ],
      [
        "Each business, isolated",
        "Row-level security in the database, checked on every table.",
      ],
      [
        "No double bookings",
        "The slot is checked again right before booking, and the database keeps appointments from overlapping.",
      ],
      [
        "Nothing made up",
        "A reply with a price or a time that does not come from your data is not sent: it waits for you to check it.",
      ],
      [
        "Almost zero cost",
        "Free tiers, and a daily cap on the one expense: the demo's model.",
      ],
    ] as [string, string][],
    code: "See the code and the decisions on GitHub",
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
          <div className="mx-auto w-full max-w-6xl px-4 py-16 sm:px-6">
            <h2 id="how" className="text-3xl">
              {t.howTitle}
            </h2>
            {/* The dots use the product's colours: the customer, the
                assistant, the person. */}
            <ol className="relative mt-10 grid gap-10 sm:grid-cols-3 sm:gap-8">
              <span
                aria-hidden
                className="absolute top-2 bottom-2 left-[9.5px] w-px bg-line sm:top-[9.5px] sm:right-0 sm:bottom-auto sm:left-0 sm:h-px sm:w-auto"
              />
              {t.steps.map((step, index) => (
                <li
                  key={step.title}
                  className="relative flex gap-4 sm:flex-col"
                >
                  <span
                    aria-hidden
                    className={`relative mt-0.5 size-5 shrink-0 rounded-full border-4 border-surface shadow-[0_0_0_1px_rgb(0_0_0/0.18)] sm:mt-0 ${
                      ["bg-muted", "bg-mark", "bg-accent"][index]
                    }`}
                  />
                  <div className="flex flex-col gap-1.5">
                    <h3 className="text-lg font-semibold">{step.title}</h3>
                    <p className="max-w-[22rem] text-muted">{step.text}</p>
                  </div>
                </li>
              ))}
            </ol>
          </div>
        </section>

        <section
          aria-labelledby="built"
          className="mx-auto grid w-full max-w-6xl gap-8 px-4 py-16 sm:px-6 lg:grid-cols-[1fr_2fr]"
        >
          <div className="flex flex-col items-start gap-5">
            <h2 id="built" className="text-3xl">
              {t.builtTitle}
            </h2>
            <a
              href={REPO}
              className="inline-flex min-h-11 items-center rounded-lg border border-line px-4 text-sm font-semibold hover:bg-surface"
            >
              {t.code}
            </a>
          </div>
          <dl className="grid gap-x-10 gap-y-7 sm:grid-cols-2">
            {t.details.map(([term, detail]) => (
              <div key={term} className="flex flex-col gap-1">
                <dt className="font-semibold">{term}</dt>
                <dd className="text-muted">{detail}</dd>
              </div>
            ))}
          </dl>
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

/** The product in one picture: a question, the offer, the choice, the booking. */
function Sheet({ t }: { t: (typeof copy)["es"]["sheet"] }) {
  const customer = "max-w-[80%] rounded-2xl rounded-tl-sm bg-surface px-4 py-3";
  const assistant =
    "ml-auto flex max-w-[88%] flex-col gap-1 rounded-2xl rounded-tr-sm border border-line bg-surface px-4 py-3";
  return (
    <figure
      aria-label={t.label}
      className="relative flex flex-col gap-3 rounded-2xl border border-line bg-background p-5 shadow-[0_30px_60px_-36px_rgb(28_35_32/0.5)] sm:p-7"
    >
      <p className="text-sm font-semibold text-muted">{t.inbox}</p>

      <div className={customer}>
        <p className="text-xs font-semibold text-muted">{t.customer}</p>
        <p>{t.question}</p>
      </div>
      <div className={assistant}>
        <p className="text-xs font-semibold text-muted">{t.assistant}</p>
        <p>{t.offer}</p>
      </div>
      <div className={customer}>
        <p className="text-xs font-semibold text-muted">{t.customer}</p>
        <p>{t.choice}</p>
      </div>
      <div className={assistant}>
        <p className="text-xs font-semibold text-muted">{t.assistant}</p>
        <p className="text-lg leading-relaxed">
          <span className="highlight sweep">{t.booked}</span>
        </p>
      </div>

      <span className="stamp absolute right-5 -bottom-4 rotate-[-8deg] rounded-md border-[3px] border-ok bg-background px-3 py-1 text-xl font-bold text-ok [font-stretch:75%] sm:right-7">
        {t.stamp}
      </span>
    </figure>
  );
}
