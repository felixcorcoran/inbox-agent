"use client";

import {
  useInfiniteQuery,
  useMutation,
  useQuery,
  useQueryClient,
} from "@tanstack/react-query";

import { ApiProblem, api, call, type Schemas } from "./client";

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

// ------------------------------------------------------------ the inbox

export type ThreadSummary = Schemas["ThreadSummary"];
export type ThreadDetail = Schemas["ThreadDetail"];
export type InboxFilter = "needs_reply" | "answered" | "closed" | "all";
export type WidgetSettings = Schemas["WidgetSettings"];

export const inboxKeys = {
  all: (id: string) => ["tenant", id, "inbox"] as const,
  list: (id: string, filter: InboxFilter) =>
    ["tenant", id, "inbox", "list", filter] as const,
  thread: (id: string, threadId: string) =>
    ["tenant", id, "inbox", "thread", threadId] as const,
  widget: (id: string) => ["tenant", id, "widget"] as const,
};

export function useThreads(id: string, filter: InboxFilter) {
  return useInfiniteQuery({
    queryKey: inboxKeys.list(id, filter),
    initialPageParam: null as string | null,
    queryFn: ({ pageParam }) =>
      call(
        api.GET("/api/v1/tenants/{tenant_id}/threads", {
          params: {
            path: { tenant_id: id },
            query: { status: filter, before: pageParam },
          },
        }),
      ),
    getNextPageParam: (page) => page.next_before,
    // A fallback in case the live stream is not available.
    refetchInterval: 30_000,
  });
}

export function useThread(id: string, threadId: string) {
  return useQuery({
    queryKey: inboxKeys.thread(id, threadId),
    queryFn: () =>
      call(
        api.GET("/api/v1/tenants/{tenant_id}/threads/{thread_id}", {
          params: { path: { tenant_id: id, thread_id: threadId } },
        }),
      ),
    refetchInterval: 30_000,
  });
}

export function useReply(id: string, threadId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (body: Schemas["Reply"]) =>
      call(
        api.POST("/api/v1/tenants/{tenant_id}/threads/{thread_id}/replies", {
          params: { path: { tenant_id: id, thread_id: threadId } },
          body,
        }),
      ),
    onSuccess: (thread) => {
      queryClient.setQueryData(inboxKeys.thread(id, threadId), thread);
      queryClient.invalidateQueries({ queryKey: inboxKeys.all(id) });
    },
    onError: () =>
      queryClient.invalidateQueries({
        queryKey: inboxKeys.thread(id, threadId),
      }),
  });
}

export function useChangeThreadStatus(id: string, threadId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (status: "open" | "closed") =>
      call(
        api.PATCH("/api/v1/tenants/{tenant_id}/threads/{thread_id}", {
          params: { path: { tenant_id: id, thread_id: threadId } },
          body: { status },
        }),
      ),
    onSuccess: (thread) => {
      queryClient.setQueryData(inboxKeys.thread(id, threadId), thread);
      queryClient.invalidateQueries({ queryKey: inboxKeys.all(id) });
    },
  });
}

export function useWidget(id: string) {
  return useQuery({
    queryKey: inboxKeys.widget(id),
    queryFn: async () => {
      try {
        return await call(
          api.GET("/api/v1/tenants/{tenant_id}/widget", tenantPath(id)),
        );
      } catch (error) {
        if (error instanceof ApiProblem && error.type === "widget-not-set-up")
          return null;
        throw error;
      }
    },
  });
}

export function usePutWidget(id: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (body: Schemas["WidgetUpdate"]) =>
      call(
        api.PUT("/api/v1/tenants/{tenant_id}/widget", {
          ...tenantPath(id),
          body,
        }),
      ),
    onSuccess: (widget) =>
      queryClient.setQueryData(inboxKeys.widget(id), widget),
  });
}

export function useRotateWidgetKey(id: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: () =>
      call(
        api.POST(
          "/api/v1/tenants/{tenant_id}/widget:rotate-key",
          tenantPath(id),
        ),
      ),
    onSuccess: (widget) =>
      queryClient.setQueryData(inboxKeys.widget(id), widget),
  });
}
