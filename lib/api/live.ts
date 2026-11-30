"use client";

import { useQueryClient } from "@tanstack/react-query";
import { useEffect, useSyncExternalStore } from "react";

import { apiToken, forgetApiToken } from "./client";
import { inboxKeys } from "./queries";

function useVisible(): boolean {
  return useSyncExternalStore(
    (onChange) => {
      document.addEventListener("visibilitychange", onChange);
      return () => document.removeEventListener("visibilitychange", onChange);
    },
    () => document.visibilityState === "visible",
    () => false,
  );
}

/**
 * Keeps the inbox fresh while the page is visible (decisión 0010).
 *
 * Reads the server-sent events stream with fetch, because EventSource cannot
 * send the Authorization header. The server closes the stream every ~55 s and
 * this reconnects; when the page is hidden, nothing is open.
 */
export function useInboxEvents(tenantId: string) {
  const queryClient = useQueryClient();
  const visible = useVisible();

  useEffect(() => {
    if (!visible) return;
    const controller = new AbortController();
    let lastSeen: string | null = null;

    async function listen() {
      while (!controller.signal.aborted) {
        try {
          const token = await apiToken();
          const url = new URL(
            `/api/v1/tenants/${tenantId}/events`,
            location.href,
          );
          if (lastSeen) url.searchParams.set("last_seen", lastSeen);
          const response = await fetch(url, {
            headers: token ? { Authorization: `Bearer ${token}` } : {},
            signal: controller.signal,
            cache: "no-store",
          });
          if (response.status === 401) forgetApiToken();
          if (!response.ok || !response.body)
            throw new Error(`${response.status}`);

          const reader = response.body
            .pipeThrough(new TextDecoderStream())
            .getReader();
          let buffer = "";
          for (;;) {
            const { value, done } = await reader.read();
            if (done) break;
            buffer += value;
            const events = buffer.split("\n\n");
            buffer = events.pop() ?? "";
            for (const event of events) {
              if (!event.includes("event: inbox.changed")) continue;
              const data = event
                .split("\n")
                .find((l) => l.startsWith("data: "));
              if (data)
                lastSeen = (JSON.parse(data.slice(6)) as { version: string })
                  .version;
              queryClient.invalidateQueries({
                queryKey: inboxKeys.all(tenantId),
              });
            }
          }
          await pause(1000, controller.signal);
        } catch {
          if (controller.signal.aborted) return;
          // The 30-second refetch in the queries covers the gap.
          await pause(5000, controller.signal);
        }
      }
    }

    void listen();
    return () => controller.abort();
  }, [tenantId, visible, queryClient]);
}

function pause(ms: number, signal: AbortSignal): Promise<void> {
  return new Promise((resolve) => {
    const timer = setTimeout(resolve, ms);
    signal.addEventListener("abort", () => {
      clearTimeout(timer);
      resolve();
    });
  });
}
