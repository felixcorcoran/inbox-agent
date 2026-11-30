"use client";

import { useParams, useRouter } from "next/navigation";
import { useState } from "react";

import { Button, Notice } from "@/components/ui";
import { explain } from "@/lib/api/messages";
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

const roleLabel: Record<Role, string> = { owner: "Dueño", staff: "Equipo" };
const dateFormat = new Intl.DateTimeFormat("es-ES", {
  day: "numeric",
  month: "long",
});

export default function TeamPage() {
  const { tenantId } = useParams<{ tenantId: string }>();
  const tenant = useTenant(tenantId);
  const isOwner = tenant.data?.role === "owner";

  return (
    <>
      <h1 className="text-2xl font-semibold tracking-tight">Equipo</h1>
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
  const failed = changeRole.error ?? remove.error;
  const owners =
    members.data?.filter((member) => member.role === "owner").length ?? 0;

  async function removeMember(member: Member) {
    const leaving = member.user_id === me.data?.id;
    const question = leaving
      ? "¿Seguro que quieres salir de este negocio?"
      : `¿Quitar a ${member.display_name} del equipo?`;
    if (!window.confirm(question)) return;
    await remove.mutateAsync(member.user_id);
    if (leaving) router.push("/app");
  }

  return (
    <section aria-labelledby="members" className="flex flex-col gap-3">
      <h2 id="members" className="font-semibold">
        Personas
      </h2>
      {members.isPending && <p className="text-muted">Cargando…</p>}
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
                  {isMe && <span className="text-muted"> (tú)</span>}
                </span>
                <span className="truncate text-sm text-muted">
                  {member.email}
                </span>
              </div>
              {isOwner && !lastOwner ? (
                <label className="flex items-center gap-2 text-sm">
                  <span className="sr-only">Rol de {member.display_name}</span>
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
                    <option value="owner">{roleLabel.owner}</option>
                    <option value="staff">{roleLabel.staff}</option>
                  </select>
                </label>
              ) : (
                <span className="text-sm text-muted">
                  {roleLabel[member.role]}
                </span>
              )}
              {(isOwner || isMe) && !lastOwner && (
                <Button
                  variant="danger"
                  disabled={remove.isPending}
                  onClick={() => removeMember(member)}
                >
                  {isMe ? "Dejar el negocio" : "Quitar"}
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

  async function createLink() {
    const invitation = await create.mutateAsync(role);
    // The token goes in the fragment (#), which browsers never send to the
    // server, so it does not end up in any access log.
    setLink(`${window.location.origin}/invitacion#${invitation.token}`);
    setCopied(false);
  }

  async function copy() {
    if (!link) return;
    await navigator.clipboard.writeText(link);
    setCopied(true);
  }

  return (
    <section aria-labelledby="invite" className="flex flex-col gap-3">
      <h2 id="invite" className="font-semibold">
        Invitar
      </h2>
      <p className="text-sm text-muted">
        Crea un enlace y envíalo por WhatsApp o por email. Sirve para una
        persona y caduca en 7 días.
      </p>
      <div className="flex flex-wrap items-end gap-3">
        <label className="flex flex-col gap-1.5 text-sm font-medium">
          Entrará como
          <select
            value={role}
            onChange={(event) => setRole(event.target.value as Role)}
            className="min-h-11 rounded-lg border border-line bg-background px-2 font-normal"
          >
            <option value="staff">{roleLabel.staff}</option>
            <option value="owner">{roleLabel.owner}</option>
          </select>
        </label>
        <Button onClick={createLink} disabled={create.isPending}>
          {create.isPending ? "Creando…" : "Crear enlace"}
        </Button>
      </div>
      {create.isError && <Notice tone="error">{explain(create.error)}</Notice>}
      {link && (
        <Notice tone="success">
          <div className="flex flex-col gap-2">
            <span>Enlace creado. Solo se muestra ahora: cópialo.</span>
            <code className="break-all rounded bg-surface px-2 py-1">
              {link}
            </code>
            <div>
              <Button variant="secondary" onClick={copy}>
                {copied ? "Copiado" : "Copiar enlace"}
              </Button>
            </div>
          </div>
        </Notice>
      )}

      {invitations.data && invitations.data.length > 0 && (
        <>
          <h3 className="text-sm font-semibold">Pendientes</h3>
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
                  {roleLabel[invitation.role]} · caduca el{" "}
                  {dateFormat.format(new Date(invitation.expires_at))}
                </span>
                <Button
                  variant="danger"
                  disabled={revoke.isPending}
                  onClick={() => revoke.mutate(invitation.id)}
                >
                  Cancelar
                </Button>
              </li>
            ))}
          </ul>
        </>
      )}
    </section>
  );
}
