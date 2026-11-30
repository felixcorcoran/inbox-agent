"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";

import { AuthCard, Notice } from "@/components/ui";
import { ApiProblem, api, call, forgetApiToken } from "@/lib/api/client";
import { authClient } from "@/lib/auth-client";

/**
 * One click to try it: an anonymous session and a sandbox business of your
 * own, copied from a template and deleted after a day (decisión 0012).
 */
export default function DemoPage() {
  const router = useRouter();
  const session = authClient.useSession();
  const [error, setError] = useState<string | null>(null);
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
            ? "Se han creado muchas demos desde tu conexión. Prueba dentro de un rato."
            : "No hemos podido preparar la demo. Recarga la página para intentarlo otra vez.",
        );
      }
    }
    void start();
  }, [session.isPending, session.data, router]);

  return (
    <AuthCard title="Preparando tu demo">
      {error ? (
        <Notice tone="error">
          {error}{" "}
          <Link href="/" className="underline">
            Volver
          </Link>
        </Notice>
      ) : (
        <p role="status" className="text-muted">
          Estamos creando una peluquería de prueba solo para ti, con sus
          servicios, horario y notas. Tarda unos segundos.
        </p>
      )}
    </AuthCard>
  );
}
