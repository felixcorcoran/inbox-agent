import Link from "next/link";

import { ApiStatus } from "./api-status";

export default function Home() {
  return (
    <main className="mx-auto flex w-full max-w-2xl flex-1 flex-col justify-center gap-6 px-4 py-16">
      <h1 className="text-3xl font-semibold tracking-tight">inbox-agent</h1>
      <p className="text-lg text-muted">
        Recepción con IA para pequeños negocios: la IA prepara la respuesta y
        propone la cita; una persona la aprueba.
      </p>
      <div className="flex flex-wrap gap-3">
        <Link
          href="/registro"
          className="inline-flex min-h-11 items-center rounded-lg bg-foreground px-4 text-sm font-medium text-background"
        >
          Crear cuenta
        </Link>
        <Link
          href="/entrar"
          className="inline-flex min-h-11 items-center rounded-lg border border-line px-4 text-sm font-medium"
        >
          Entrar
        </Link>
      </div>
      <p className="text-muted">En construcción.</p>
      <ApiStatus />
    </main>
  );
}
