import createClient, { type Middleware } from "openapi-fetch";

import { authClient } from "@/lib/auth-client";

import type { components, paths } from "./schema";

export type Schemas = components["schemas"];

/** An RFC 9457 problem from the API, with its stable `type`. */
export class ApiProblem extends Error {
  constructor(
    readonly status: number,
    readonly type: string,
    title: string,
  ) {
    super(title);
  }
}

// FastAPI accepts a short-lived JWT from Better Auth (decisiones 0004 y 0014).
// It is cached until 30 seconds before it expires.
let cached: { token: string; expiresAt: number } | null = null;

export async function apiToken(): Promise<string | null> {
  if (cached && cached.expiresAt - 30_000 > Date.now()) return cached.token;
  const { data, error } = await authClient.token();
  if (error || !data?.token) {
    cached = null;
    return null;
  }
  const payload = JSON.parse(atob(data.token.split(".")[1]!)) as {
    exp: number;
  };
  cached = { token: data.token, expiresAt: payload.exp * 1000 };
  return data.token;
}

export function forgetApiToken() {
  cached = null;
}

const auth: Middleware = {
  async onRequest({ request }) {
    const value = await apiToken();
    if (value) request.headers.set("Authorization", `Bearer ${value}`);
    return request;
  },
  async onResponse({ response }) {
    if (response.status === 401) cached = null;
    return response;
  },
};

export const api = createClient<paths>({ baseUrl: "" });
api.use(auth);

/** For the public chat widget: no session, no token from Better Auth. */
export const publicApi = createClient<paths>({ baseUrl: "" });

/** Returns the data, or throws an ApiProblem that the UI can explain. */
export async function call<T>(
  request: Promise<{ data?: T; error?: unknown; response: Response }>,
): Promise<T> {
  const { data, error, response } = await request;
  if (response.ok) return data as T;
  const problem = (error ?? {}) as { type?: string; title?: string };
  throw new ApiProblem(
    response.status,
    problem.type ?? `http-${response.status}`,
    problem.title ?? response.statusText,
  );
}
