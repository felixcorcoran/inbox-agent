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

// ------------------------------------------------------------ the catalog

export type Service = Schemas["ServiceOut"];
export type Resource = Schemas["ResourceOut"];
export type Interval = Schemas["Interval"];
export type Slot = Schemas["SlotOut"];

export const catalogKeys = {
  services: (id: string) => ["tenant", id, "services"] as const,
  resources: (id: string) => ["tenant", id, "resources"] as const,
  hours: (id: string) => ["tenant", id, "opening-hours"] as const,
  availability: (id: string, service: string, from: string, days: number) =>
    ["tenant", id, "availability", service, from, days] as const,
};

export function useServices(id: string) {
  return useQuery({
    queryKey: catalogKeys.services(id),
    queryFn: () =>
      call(api.GET("/api/v1/tenants/{tenant_id}/services", tenantPath(id))),
  });
}

export function useResources(id: string) {
  return useQuery({
    queryKey: catalogKeys.resources(id),
    queryFn: () =>
      call(api.GET("/api/v1/tenants/{tenant_id}/resources", tenantPath(id))),
  });
}

export function useOpeningHours(id: string) {
  return useQuery({
    queryKey: catalogKeys.hours(id),
    queryFn: () =>
      call(
        api.GET("/api/v1/tenants/{tenant_id}/opening-hours", tenantPath(id)),
      ),
  });
}

export function useAvailability(
  id: string,
  service: string | null,
  from: string,
  days: number,
) {
  return useQuery({
    queryKey: catalogKeys.availability(id, service ?? "", from, days),
    enabled: Boolean(service),
    queryFn: () =>
      call(
        api.GET("/api/v1/tenants/{tenant_id}/availability", {
          params: {
            path: { tenant_id: id },
            query: { service_id: service!, from, days },
          },
        }),
      ),
  });
}

/** After any catalog change, availability is stale too. */
function useInvalidateCatalog(id: string) {
  const queryClient = useQueryClient();
  return (key: readonly unknown[]) => {
    queryClient.invalidateQueries({ queryKey: key });
    queryClient.invalidateQueries({ queryKey: ["tenant", id, "availability"] });
  };
}

export function useCreateService(id: string) {
  const invalidate = useInvalidateCatalog(id);
  return useMutation({
    mutationFn: (body: Schemas["ServiceCreate"]) =>
      call(
        api.POST("/api/v1/tenants/{tenant_id}/services", {
          ...tenantPath(id),
          body,
        }),
      ),
    onSuccess: () => invalidate(catalogKeys.services(id)),
  });
}

export function useUpdateService(id: string) {
  const invalidate = useInvalidateCatalog(id);
  return useMutation({
    mutationFn: ({
      service_id,
      ...body
    }: Schemas["ServiceUpdate"] & { service_id: string }) =>
      call(
        api.PATCH("/api/v1/tenants/{tenant_id}/services/{service_id}", {
          params: { path: { tenant_id: id, service_id } },
          body,
        }),
      ),
    onSuccess: () => invalidate(catalogKeys.services(id)),
  });
}

export function useCreateResource(id: string) {
  const invalidate = useInvalidateCatalog(id);
  return useMutation({
    mutationFn: (name: string) =>
      call(
        api.POST("/api/v1/tenants/{tenant_id}/resources", {
          ...tenantPath(id),
          body: { name },
        }),
      ),
    onSuccess: () => invalidate(catalogKeys.resources(id)),
  });
}

export function useUpdateResource(id: string) {
  const invalidate = useInvalidateCatalog(id);
  return useMutation({
    mutationFn: ({
      resource_id,
      ...body
    }: Schemas["ResourceUpdate"] & { resource_id: string }) =>
      call(
        api.PATCH("/api/v1/tenants/{tenant_id}/resources/{resource_id}", {
          params: { path: { tenant_id: id, resource_id } },
          body,
        }),
      ),
    onSuccess: () => invalidate(catalogKeys.resources(id)),
  });
}

export function useSaveOpeningHours(id: string) {
  const invalidate = useInvalidateCatalog(id);
  return useMutation({
    mutationFn: (intervals: Interval[]) =>
      call(
        api.PUT("/api/v1/tenants/{tenant_id}/opening-hours", {
          ...tenantPath(id),
          body: { intervals },
        }),
      ),
    onSuccess: () => invalidate(catalogKeys.hours(id)),
  });
}

export function useUpdateTenant(id: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (body: Schemas["TenantUpdate"]) =>
      call(
        api.PATCH("/api/v1/tenants/{tenant_id}", { ...tenantPath(id), body }),
      ),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: keys.tenant(id) });
      queryClient.invalidateQueries({ queryKey: keys.me });
      queryClient.invalidateQueries({
        queryKey: ["tenant", id, "availability"],
      });
    },
  });
}
