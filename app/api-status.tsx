"use client";

import { useEffect, useState } from "react";

type Status = "checking" | "ok" | "down";

const labels: Record<Status, string> = {
  checking: "Comprobando la API…",
  ok: "API y base de datos funcionando",
  down: "La API o la base de datos no responden",
};

/** Calls FastAPI's health check through the same-origin /api/v1 rewrite. */
export function ApiStatus() {
  const [status, setStatus] = useState<Status>("checking");

  useEffect(() => {
    const controller = new AbortController();
    fetch("/api/v1/healthz", { signal: controller.signal, cache: "no-store" })
      .then((response) => setStatus(response.ok ? "ok" : "down"))
      .catch((error: unknown) => {
        if (!controller.signal.aborted) {
          console.error(error);
          setStatus("down");
        }
      });
    return () => controller.abort();
  }, []);

  const color =
    status === "ok" ? "bg-ok" : status === "down" ? "bg-bad" : "bg-muted";

  return (
    <p role="status" className="flex items-center gap-2 text-sm">
      <span aria-hidden className={`size-2.5 rounded-full ${color}`} />
      {labels[status]}
    </p>
  );
}
