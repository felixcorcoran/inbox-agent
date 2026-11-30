"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";

import { AuthCard, Notice } from "@/components/ui";
import { ApiProblem, api, call, forgetApiToken } from "@/lib/api/client";
import { authClient } from "@/lib/auth-client";
import { useCopy } from "@/lib/i18n/client";
import { defineCopy } from "@/lib/i18n/locale";

const copy = defineCopy({
  es: {
    tooMany:
      "Se han creado muchas demos desde tu conexión. Prueba dentro de un rato.",
    failed:
      "No hemos podido preparar la demo. Recarga la página para intentarlo otra vez.",
    title: "Preparando tu demo",
    back: "Volver",
    preparing:
      "Estamos creando una peluquería de prueba solo para ti, con sus servicios, horario y notas. Tarda unos segundos.",
  },
  en: {
    tooMany:
      "Many demos have been created from your connection. Try again in a while.",
    failed: "We could not prepare the demo. Reload the page to try again.",
    title: "Preparing your demo",
    back: "Back",
    preparing:
      "We are creating a sandbox salon just for you, with its services, hours and notes. It takes a few seconds.",
  },
});

/**
 * One click to try it: an anonymous session and a sandbox business of your
 * own, copied from a template and deleted after a day (decisión 0012).
 */
export default function DemoPage() {
  const router = useRouter();
  const session = authClient.useSession();
  const t = useCopy(copy);
  const [error, setError] = useState<"tooMany" | "failed" | null>(null);
  const started = useRef(false);

  useEffect(() => {
    if (session.isPending || started.current) return;
    started.current = true;

    async function start() {
      try {
        if (!session.data) {
          const { error } = await authClient.signIn.anonymous();
          if (error)
            throw new Error(error.message ?? "anonymous sign-in failed");
          forgetApiToken();
        }
        const sandbox = await call(api.POST("/api/v1/demo/sandboxes"));
        router.replace(`/app/${sandbox.tenant_id}?demo=1`);
      } catch (problem) {
        setError(
          problem instanceof ApiProblem && problem.status === 429
            ? "tooMany"
            : "failed",
        );
      }
    }
    void start();
  }, [session.isPending, session.data, router]);

  return (
    <AuthCard title={t.title}>
      {error ? (
        <Notice tone="error">
          {t[error]}{" "}
          <Link href="/" className="underline">
            {t.back}
          </Link>
        </Notice>
      ) : (
        <p role="status" className="text-muted">
          {t.preparing}
        </p>
      )}
    </AuthCard>
  );
}
