"use client";

import { useLocale } from "@/lib/i18n/client";
import type { Locale } from "@/lib/i18n/locale";

import { ApiProblem } from "./client";

// The API speaks English with stable problem types; the interface explains
// them in the user's language.
const messages: Record<Locale, Record<string, string>> = {
  es: {
    "not-authenticated": "Tu sesión ha caducado. Vuelve a entrar.",
    "tenant-not-found": "Este negocio no existe o no formas parte de él.",
    "owners-only": "Solo los dueños del negocio pueden hacer esto.",
    "last-owner":
      "El negocio tiene que tener al menos un dueño. Nombra a otra persona dueña primero.",
    "member-not-found": "Esta persona ya no está en el equipo.",
    "too-many-tenants": "Puedes ser dueño de 10 negocios como mucho.",
    "invitation-not-found": "Este enlace de invitación no es válido.",
    "invitation-revoked": "Esta invitación se ha cancelado.",
    "invitation-used": "Esta invitación ya se ha usado.",
    "invitation-expired": "Esta invitación ha caducado. Pide otra.",
    "already-a-member": "Ya formas parte de este equipo.",
    "name-taken": "Ya hay otro con ese nombre.",
    "service-not-found": "Este servicio no existe o está archivado.",
    "resource-not-found": "Esta persona o puesto ya no existe.",
    "invalid-opening-hours":
      "Revisa el horario: hay tramos que se solapan o que cierran antes de abrir.",
    "validation-error":
      "Revisa los datos: hay alguno que no es válido. Una web se escribe así: https://www.tunegocio.es",
    "thread-not-found": "Esta conversación ya no existe.",
    "thread-changed":
      "El cliente ha escrito algo nuevo. Léelo y vuelve a enviar.",
    "widget-not-set-up": "El chat todavía no está activado.",
    "rate-limited": "Demasiados intentos seguidos. Espera un poco.",
    "draft-not-found": "Esta respuesta ya no existe.",
    "draft-not-pending": "Esta respuesta ya se envió o se descartó.",
    "draft-superseded":
      "El cliente ha escrito algo nuevo: el asistente prepara otra respuesta.",
    "slot-taken": "Esa hora ya no está libre.",
    "assistant-not-configured": "El asistente no está disponible ahora mismo.",
    "knowledge-full": "No caben más notas. Borra alguna antes.",
    "document-duplicate": "Ya hay una nota con este mismo texto.",
    "document-not-found": "Esta nota ya no existe.",
    "booking-not-found": "Esta cita ya no está confirmada.",
    "billing-unavailable": "Los pagos no están disponibles en este negocio.",
    "billing-provider-error":
      "No hemos podido conectar con el sistema de pagos. Inténtalo en un momento.",
    "no-subscription": "Este negocio todavía no tiene ninguna suscripción.",
    "account-required":
      "Para esto necesitas una cuenta. Créala gratis desde la portada.",
    unknown: "Algo ha fallado. Inténtalo de nuevo.",
    offline:
      "No hemos podido conectar. Revisa tu conexión e inténtalo de nuevo.",
  },
  en: {
    "not-authenticated": "Your session has expired. Please sign in again.",
    "tenant-not-found":
      "This business does not exist or you are not part of it.",
    "owners-only": "Only the business owners can do this.",
    "last-owner":
      "The business needs at least one owner. Make someone else an owner first.",
    "member-not-found": "This person is no longer on the team.",
    "too-many-tenants": "You can own 10 businesses at most.",
    "invitation-not-found": "This invitation link is not valid.",
    "invitation-revoked": "This invitation has been cancelled.",
    "invitation-used": "This invitation has already been used.",
    "invitation-expired": "This invitation has expired. Ask for a new one.",
    "already-a-member": "You are already on this team.",
    "name-taken": "There is already one with that name.",
    "service-not-found": "This service does not exist or has been archived.",
    "resource-not-found": "This person or station no longer exists.",
    "invalid-opening-hours":
      "Check the hours: some slots overlap or close before they open.",
    "validation-error":
      "Check the details: something is not valid. A website looks like this: https://www.yourbusiness.com",
    "thread-not-found": "This conversation no longer exists.",
    "thread-changed": "The customer has written again. Read it and send again.",
    "widget-not-set-up": "The chat is not turned on yet.",
    "rate-limited": "Too many attempts in a row. Please wait a moment.",
    "draft-not-found": "This reply no longer exists.",
    "draft-not-pending": "This reply has already been sent or discarded.",
    "draft-superseded":
      "The customer has written again: the assistant is preparing another reply.",
    "slot-taken": "That time is no longer free.",
    "assistant-not-configured": "The assistant is not available right now.",
    "knowledge-full": "There is no room for more notes. Delete one first.",
    "document-duplicate": "There is already a note with this exact text.",
    "document-not-found": "This note no longer exists.",
    "booking-not-found": "This appointment is no longer confirmed.",
    "billing-unavailable": "Payments are not available for this business.",
    "billing-provider-error":
      "We could not reach the payment system. Try again in a moment.",
    "no-subscription": "This business has no subscription yet.",
    "account-required":
      "You need an account for this. Create one for free from the home page.",
    unknown: "Something went wrong. Please try again.",
    offline: "We could not connect. Check your connection and try again.",
  },
};

export function explain(error: unknown, locale: Locale): string {
  const text = messages[locale];
  if (error instanceof ApiProblem) return text[error.type] ?? text.unknown!;
  return text.offline!;
}

/** `explain` in the current language. */
export function useExplain() {
  const locale = useLocale();
  return (error: unknown) => explain(error, locale);
}
