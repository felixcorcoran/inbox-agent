"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { api, call, type Schemas } from "./client";

export type Me = Schemas["Me"];
export type Tenant = Schemas["TenantSummary"];
export type Member = Schemas["MemberOut"];
export type Invitation = Schemas["InvitationOut"];
export type Role = Member["role"];

export const keys = {
  me: ["me"] as const,
  tenant: (id: string) => ["tenant", id] as const,
  members: (id: string) => ["tenant", id, "members"] as const,
  invitations: (id: string) => ["tenant", id, "invitations"] as const,
};

const tenantPath = (tenant_id: string) => ({ params: { path: { tenant_id } } });

export function useMe() {
  return useQuery({
    queryKey: keys.me,
    queryFn: () => call(api.GET("/api/v1/me")),
  });
}

export function useTenant(id: string) {
  return useQuery({
    queryKey: keys.tenant(id),
    queryFn: () => call(api.GET("/api/v1/tenants/{tenant_id}", tenantPath(id))),
  });
}

export function useMembers(id: string) {
  return useQuery({
    queryKey: keys.members(id),
    queryFn: () =>
      call(api.GET("/api/v1/tenants/{tenant_id}/members", tenantPath(id))),
  });
}

export function useInvitations(id: string, enabled: boolean) {
  return useQuery({
    queryKey: keys.invitations(id),
    enabled,
    queryFn: () =>
      call(api.GET("/api/v1/tenants/{tenant_id}/invitations", tenantPath(id))),
  });
}

export function useCreateTenant() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (name: string) =>
      call(api.POST("/api/v1/tenants", { body: { name } })),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: keys.me }),
  });
}

export function useCreateInvitation(id: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (role: Role) =>
      call(
        api.POST("/api/v1/tenants/{tenant_id}/invitations", {
          ...tenantPath(id),
          body: { role },
        }),
      ),
    onSuccess: () =>
      queryClient.invalidateQueries({ queryKey: keys.invitations(id) }),
  });
}

export function useRevokeInvitation(id: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (invitation_id: string) =>
      call(
        api.DELETE("/api/v1/tenants/{tenant_id}/invitations/{invitation_id}", {
          params: { path: { tenant_id: id, invitation_id } },
        }),
      ),
    onSuccess: () =>
      queryClient.invalidateQueries({ queryKey: keys.invitations(id) }),
  });
}

export function useChangeRole(id: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ user_id, role }: { user_id: string; role: Role }) =>
      call(
        api.PATCH("/api/v1/tenants/{tenant_id}/members/{user_id}", {
          params: { path: { tenant_id: id, user_id } },
          body: { role },
        }),
      ),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: keys.members(id) });
      queryClient.invalidateQueries({ queryKey: keys.tenant(id) });
      queryClient.invalidateQueries({ queryKey: keys.me });
    },
  });
}

export function useRemoveMember(id: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (user_id: string) =>
      call(
        api.DELETE("/api/v1/tenants/{tenant_id}/members/{user_id}", {
          params: { path: { tenant_id: id, user_id } },
        }),
      ),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: keys.members(id) });
      queryClient.invalidateQueries({ queryKey: keys.me });
    },
  });
}
