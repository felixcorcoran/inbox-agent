import { useState } from "react";

/**
 * Which messages arrived while the list was on screen, so only those slide in.
 *
 * The first time there is data, everything in it counts as already shown:
 * opening a conversation does not animate its whole history.
 */
export function useArrivals(
  ids: readonly string[] | undefined,
): (id: string) => boolean {
  const [shown, setShown] = useState<ReadonlySet<string> | null>(null);
  if (shown === null && ids) setShown(new Set(ids));
  return (id) => shown !== null && !shown.has(id);
}
