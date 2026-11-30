import Link from "next/link";

const REPO = "https://github.com/felixcorcoran/inbox-agent";

const STEPS = [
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
];

const DETAILS = [
  "Next.js y React delante; FastAPI en Python detrás; PostgreSQL con pgvector.",
  "Cada negocio aislado con seguridad a nivel de fila, comprobado en cada tabla.",
  "El asistente solo puede leer: las citas se crean al aprobar, y la base de datos impide solapes.",
  "Precios u horas que no salen de tus datos marcan la respuesta para revisarla.",
  "Coste cero: planes gratuitos y ninguna tarjeta.",
];

export default function Home() {
  return (
    <main className="mx-auto flex w-full max-w-3xl flex-1 flex-col gap-12 px-4 py-16">
      <header className="flex flex-col gap-5">
        <p className="text-sm font-semibold">inbox-agent</p>
        <h1 className="text-4xl font-semibold tracking-tight text-balance">
          La recepción de tu negocio, con la respuesta ya preparada.
        </h1>
        <p className="text-lg text-muted">
          Para peluquerías, estudios de uñas y negocios pequeños que contestan
          las mismas preguntas todo el día: la IA escribe la respuesta y propone
          la cita; una persona la aprueba.
        </p>
        <div className="flex flex-wrap gap-3">
          <Link
            href="/demo"
            className="inline-flex min-h-12 items-center rounded-lg bg-foreground px-5 font-medium text-background"
          >
            Probar la demo
          </Link>
          <Link
            href="/registro"
            className="inline-flex min-h-12 items-center rounded-lg border border-line px-5 font-medium"
          >
            Crear cuenta
          </Link>
          <Link
            href="/entrar"
            className="inline-flex min-h-12 items-center px-2 underline"
          >
            Entrar
          </Link>
        </div>
        <p className="text-sm text-muted">
          La demo no pide registro: crea una peluquería de prueba solo para ti,
          que se borra al día siguiente.
        </p>
      </header>

      <section aria-labelledby="how" className="flex flex-col gap-4">
        <h2 id="how" className="text-xl font-semibold">
          Cómo funciona
        </h2>
        <ol className="grid gap-4 sm:grid-cols-3">
          {STEPS.map((step, index) => (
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
          Cómo está hecho
        </h2>
        <ul className="flex list-disc flex-col gap-2 pl-5 text-muted">
          {DETAILS.map((detail) => (
            <li key={detail}>{detail}</li>
          ))}
        </ul>
        <p>
          El código y las decisiones de arquitectura, con su porqué, están en{" "}
          <a href={REPO} className="underline">
            GitHub
          </a>
          .
        </p>
      </section>

      <footer className="border-t border-line pt-6 text-sm text-muted">
        Proyecto de portfolio de Félix Corcoran.
      </footer>
    </main>
  );
}
