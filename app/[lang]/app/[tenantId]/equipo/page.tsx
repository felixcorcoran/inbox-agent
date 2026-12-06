"use client";

import { useParams, useRouter } from "next/navigation";
import { useState } from "react";

import { useTenantTitle } from "@/components/document-title";
import { Button, Notice } from "@/components/ui";
import { useExplain } from "@/lib/api/messages";
import {
  useChangeRole,
  useCreateInvitation,
  useInvitations,
  useMe,
  useMembers,
  useRemoveMember,
  useRevokeInvitation,
  useTenant,
  type Member,
  type Role,
} from "@/lib/api/queries";

import { useCopy, useFormat } from "@/lib/i18n/client";
import { defineCopy } from "@/lib/i18n/locale";

const copy = defineCopy({
  es: {
    title: "Equipo",
    role: { owner: "Dueño", staff: "Equipo" } as Record<Role, string>,
    confirmLeave: "¿Seguro que quieres salir de este negocio?",
    confirmRemove: (name: string) => `¿Quitar a ${name} del equipo?`,
    people: "Personas",
    loading: "Cargando…",
    you: " (tú)",
    roleOf: (name: string) => `Rol de ${name}`,
    leave: "Dejar el negocio",
    remove: "Quitar",
    invite: "Invitar",
    inviteLead:
      "Crea un enlace y envíalo por WhatsApp o por email. Sirve para una persona y caduca en 7 días.",
    joinsAs: "Entrará como",
    creating: "Creando…",
    createLink: "Crear enlace",
    created: "Enlace creado. Solo se muestra ahora: cópialo.",
    copied: "Copiado",
    copyLink: "Copiar enlace",
    pending: "Pendientes",
    expires: (date: string) => ` · caduca el ${date}`,
    cancel: "Cancelar",
  },
  en: {
    title: "Team",
    role: { owner: "Owner", staff: "Staff" } as Record<Role, string>,
    confirmLeave: "Are you sure you want to leave this business?",
    confirmRemove: (name: string) => `Remove ${name} from the team?`,
    people: "People",
    loading: "Loading…",
    you: " (you)",
    roleOf: (name: string) => `${name}'s role`,
    leave: "Leave the business",
    remove: "Remove",
    invite: "Invite",
    inviteLead:
      "Create a link and send it by WhatsApp or email. It works for one person and expires in 7 days.",
    joinsAs: "Joins as",
    creating: "Creating…",
    createLink: "Create link",
    created: "Link created. It is only shown now: copy it.",
    copied: "Copied",
    copyLink: "Copy link",
    pending: "Pending",
    expires: (date: string) => ` · expires on ${date}`,
    cancel: "Cancel",
  },
});

export default function TeamPage() {
  const { tenantId } = useParams<{ tenantId: string }>();
  const tenant = useTenant(tenantId);
  const isOwner = tenant.data?.role === "owner";
  const t = useCopy(copy);
  useTenantTitle(t.title);

  return (
    <>
      <h1 className="text-3xl">{t.title}</h1>
      <Members tenantId={tenantId} isOwner={isOwner} />
      {isOwner && <Invitations tenantId={tenantId} />}
    </>
  );
}

function Members({
  tenantId,
  isOwner,
}: {
  tenantId: string;
  isOwner: boolean;
}) {
  const router = useRouter();
  const me = useMe();
  const members = useMembers(tenantId);
  const changeRole = useChangeRole(tenantId);
  const remove = useRemoveMember(tenantId);
  const t = useCopy(copy);
  const explain = useExplain();
  const failed = changeRole.error ?? remove.error;
  const owners =
    members.data?.filter((member) => member.role === "owner").length ?? 0;

  async function removeMember(member: Member) {
    const leaving = member.user_id === me.data?.id;
    const question = leaving
      ? t.confirmLeave
      : t.confirmRemove(member.display_name);
    if (!window.confirm(question)) return;
    await remove.mutateAsync(member.user_id);
    if (leaving) router.push("/app");
  }

  return (
    <section aria-labelledby="members" className="flex flex-col gap-3">
      <h2 id="members" className="font-semibold">
        {t.people}
      </h2>
      {members.isPending && <p className="text-muted">{t.loading}</p>}
      {failed && <Notice tone="error">{explain(failed)}</Notice>}
      <ul className="flex flex-col divide-y divide-line rounded-lg border border-line">
        {members.data?.map((member) => {
          const isMe = member.user_id === me.data?.id;
          // The API refuses to leave a business without an owner (last-owner).
          const lastOwner = member.role === "owner" && owners === 1;
          return (
            <li
              key={member.user_id}
              className="flex flex-wrap items-center gap-x-4 gap-y-2 px-4 py-3"
            >
              <div className="flex min-w-0 flex-1 flex-col">
                <span className="font-medium">
                  {member.display_name}
                  {isMe && <span className="text-muted">{t.you}</span>}
                </span>
                <span className="truncate text-sm text-muted">
                  {member.email}
                </span>
              </div>
              {isOwner && !lastOwner ? (
                <label className="flex items-center gap-2 text-sm">
                  <span className="sr-only">
                    {t.roleOf(member.display_name)}
                  </span>
                  <select
                    value={member.role}
                    disabled={changeRole.isPending}
                    onChange={(event) =>
                      changeRole.mutate({
                        user_id: member.user_id,
                        role: event.target.value as Role,
                      })
                    }
                    className="min-h-11 rounded-lg border border-line bg-background px-2"
                  >
                    <option value="owner">{t.role.owner}</option>
                    <option value="staff">{t.role.staff}</option>
                  </select>
                </label>
              ) : (
                <span className="text-sm text-muted">
                  {t.role[member.role]}
                </span>
              )}
              {(isOwner || isMe) && !lastOwner && (
                <Button
                  variant="danger"
                  disabled={remove.isPending}
                  onClick={() => removeMember(member)}
                >
                  {isMe ? t.leave : t.remove}
                </Button>
              )}
            </li>
          );
        })}
      </ul>
    </section>
  );
}

function Invitations({ tenantId }: { tenantId: string }) {
  const invitations = useInvitations(tenantId, true);
  const create = useCreateInvitation(tenantId);
  const revoke = useRevokeInvitation(tenantId);
  const [role, setRole] = useState<Role>("staff");
  const [link, setLink] = useState<string | null>(null);
  const [copied, setCopied] = useState(false);
  const t = useCopy(copy);
  const explain = useExplain();
  const { tag } = useFormat();
  const dateFormat = new Intl.DateTimeFormat(tag, {
    day: "numeric",
    month: "long",
  });

  async function createLink() {
    const invitation = await create.mutateAsync(role);
    // The token goes in the fragment (#), which browsers never send to the
    // server, so it does not end up in any access log.
    setLink(`${window.location.origin}/invitacion#${invitation.token}`);
    setCopied(false);
  }

  async function copyLink() {
    if (!link) return;
    await navigator.clipboard.writeText(link);
    setCopied(true);
  }

  return (
    <section aria-labelledby="invite" className="flex flex-col gap-3">
      <h2 id="invite" className="font-semibold">
        {t.invite}
      </h2>
      <p className="text-sm text-muted">{t.inviteLead}</p>
      <div className="flex flex-wrap items-end gap-3">
        <label className="flex flex-col gap-1.5 text-sm font-medium">
          {t.joinsAs}
          <select
            value={role}
            onChange={(event) => setRole(event.target.value as Role)}
            className="min-h-11 rounded-lg border border-line bg-background px-2 font-normal"
          >
            <option value="staff">{t.role.staff}</option>
            <option value="owner">{t.role.owner}</option>
          </select>
        </label>
        <Button onClick={createLink} disabled={create.isPending}>
          {create.isPending ? t.creating : t.createLink}
        </Button>
      </div>
      {create.isError && <Notice tone="error">{explain(create.error)}</Notice>}
      {link && (
        <Notice tone="success">
          <div className="flex flex-col gap-2">
            <span>{t.created}</span>
            <code className="break-all rounded bg-surface px-2 py-1">
              {link}
            </code>
            <div>
              <Button variant="secondary" onClick={copyLink}>
                {copied ? t.copied : t.copyLink}
              </Button>
            </div>
          </div>
        </Notice>
      )}

      {invitations.data && invitations.data.length > 0 && (
        <>
          <h3 className="text-sm font-semibold">{t.pending}</h3>
          {revoke.isError && (
            <Notice tone="error">{explain(revoke.error)}</Notice>
          )}
          <ul className="flex flex-col divide-y divide-line rounded-lg border border-line">
            {invitations.data.map((invitation) => (
              <li
                key={invitation.id}
                className="flex flex-wrap items-center justify-between gap-3 px-4 py-3 text-sm"
              >
                <span>
                  {t.role[invitation.role]}
                  {t.expires(
                    dateFormat.format(new Date(invitation.expires_at)),
                  )}
                </span>
                <Button
                  variant="danger"
                  disabled={revoke.isPending}
                  onClick={() => revoke.mutate(invitation.id)}
                >
                  {t.cancel}
                </Button>
              </li>
            ))}
          </ul>
        </>
      )}
    </section>
  );
}
