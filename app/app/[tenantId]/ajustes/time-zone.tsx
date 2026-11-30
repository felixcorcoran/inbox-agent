"use client";

import { Notice } from "@/components/ui";
import { explain } from "@/lib/api/messages";
import { useUpdateTenant } from "@/lib/api/queries";

const ZONES = [
  { value: "Europe/Madrid", label: "Península y Baleares" },
  { value: "Atlantic/Canary", label: "Canarias" },
  { value: "Europe/Lisbon", label: "Portugal" },
  { value: "Europe/London", label: "Reino Unido" },
];

export function TimeZone({
  tenantId,
  isOwner,
  current,
}: {
  tenantId: string;
  isOwner: boolean;
  current: string;
}) {
  const update = useUpdateTenant(tenantId);
  const options = ZONES.some((z) => z.value === current)
    ? ZONES
    : [{ value: current, label: current }, ...ZONES];

  return (
    <section aria-labelledby="tz" className="flex flex-col gap-3">
      <h2 id="tz" className="text-lg font-semibold">
        Zona horaria
      </h2>
      <label className="flex flex-col gap-1.5 text-sm font-medium">
        El horario y las citas se cuentan en
        <select
          value={current}
          disabled={!isOwner || update.isPending}
          onChange={(e) => update.mutate({ timezone: e.target.value })}
          className="min-h-11 max-w-xs rounded-lg border border-line bg-background px-2 font-normal"
        >
          {options.map((zone) => (
            <option key={zone.value} value={zone.value}>
              {zone.label}
            </option>
          ))}
        </select>
      </label>
      {update.isError && <Notice tone="error">{explain(update.error)}</Notice>}
    </section>
  );
}
