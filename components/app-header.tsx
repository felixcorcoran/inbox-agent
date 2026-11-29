"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useQueryClient } from "@tanstack/react-query";
import type { ReactNode } from "react";

import { forgetApiToken } from "@/lib/api/client";
import { authClient } from "@/lib/auth-client";

export function AppHeader({ children }: { children?: ReactNode }) {
  const router = useRouter();
  const queryClient = useQueryClient();

  async function signOut() {
    await authClient.signOut();
    forgetApiToken();
    queryClient.clear();
    router.push("/entrar");
  }

  return (
    <header className="border-b border-line">
      <div className="mx-auto flex w-full max-w-3xl flex-wrap items-center gap-x-6 gap-y-2 px-4 py-3">
        <Link href="/app" className="font-semibold">
          inbox-agent
        </Link>
        <nav
          aria-label="Negocio"
          className="flex flex-1 flex-wrap gap-4 text-sm"
        >
          {children}
        </nav>
        <button
          type="button"
          onClick={signOut}
          className="min-h-11 text-sm underline"
        >
          Salir
        </button>
      </div>
    </header>
  );
}
