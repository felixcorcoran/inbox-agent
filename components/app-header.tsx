"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useQueryClient } from "@tanstack/react-query";
import type { ReactNode } from "react";

import { forgetApiToken } from "@/lib/api/client";
import { authClient } from "@/lib/auth-client";
import { useCopy } from "@/lib/i18n/client";
import { defineCopy } from "@/lib/i18n/locale";

import { LanguageSwitch } from "./language-switch";

const copy = defineCopy({
  es: { signOut: "Cerrar sesión", business: "Negocio" },
  en: { signOut: "Sign out", business: "Business" },
});

export function AppHeader({
  title,
  children,
}: {
  /** The business being viewed, next to the logo. */
  title?: string;
  /** Links for the business, on their own row. */
  children?: ReactNode;
}) {
  const router = useRouter();
  const queryClient = useQueryClient();
  const t = useCopy(copy);

  async function signOut() {
    await authClient.signOut();
    forgetApiToken();
    queryClient.clear();
    router.push("/entrar");
  }

  return (
    <header className="border-b border-line">
      <div className="mx-auto flex w-full max-w-3xl items-center gap-3 px-4 pt-3 pb-1">
        <Link href="/app" className="shrink-0 font-semibold">
          inbox-agent
        </Link>
        {title && (
          <>
            <span aria-hidden className="text-muted">
              /
            </span>
            <span className="min-w-0 flex-1 truncate font-medium">{title}</span>
          </>
        )}
        <LanguageSwitch className={title ? "" : "ml-auto"} />
        <button
          type="button"
          onClick={signOut}
          className="min-h-11 shrink-0 text-sm underline"
        >
          {t.signOut}
        </button>
      </div>
      {children && (
        <nav
          aria-label={t.business}
          // One row that scrolls sideways on narrow screens instead of wrapping.
          className="mx-auto flex w-full max-w-3xl gap-5 overflow-x-auto px-4 text-sm whitespace-nowrap"
        >
          {children}
        </nav>
      )}
    </header>
  );
}
