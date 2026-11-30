"use client";

import { Notice } from "@/components/ui";
import { useExplain } from "@/lib/api/messages";
import { useUpdateTenant } from "@/lib/api/queries";
import { useCopy } from "@/lib/i18n/client";
import { defineCopy } from "@/lib/i18n/locale";

const copy = defineCopy({
  es: {
    title: "Zona horaria",
    label: "El horario y las citas se cuentan en",
    zones: [
      { value: "Europe/Madrid", label: "Península y Baleares" },
      { value: "Atlantic/Canary", label: "Canarias" },
      { value: "Europe/Lisbon", label: "Portugal" },
      { value: "Europe/London", label: "Reino Unido" },
    ],
  },
  en: {
    title: "Time zone",
    label: "Opening hours and appointments are counted in",
    zones: [
      {
        value: "Europe/Madrid",
        label: "Mainland Spain and the Balearic Islands",
      },
      { value: "Atlantic/Canary", label: "Canary Islands" },
      { value: "Europe/Lisbon", label: "Portugal" },
      { value: "Europe/London", label: "United Kingdom" },
    ],
  },
});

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
  const t = useCopy(copy);
  const explain = useExplain();
  const options = t.zones.some((z) => z.value === current)
    ? t.zones
    : [{ value: current, label: current }, ...t.zones];

  return (
    <section aria-labelledby="tz" className="flex flex-col gap-3">
      <h2 id="tz" className="text-lg font-semibold">
        {t.title}
      </h2>
      <label className="flex flex-col gap-1.5 text-sm font-medium">
        {t.label}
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
