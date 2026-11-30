import { ApiProblem } from "./client";

// The API speaks English with stable problem types; the interface explains
// them in the user's language.
const messages: Record<string, string> = {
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
};

export function explain(error: unknown): string {
  if (error instanceof ApiProblem)
    return messages[error.type] ?? "Algo ha fallado. Inténtalo de nuevo.";
  return "No hemos podido conectar. Revisa tu conexión e inténtalo de nuevo.";
}
