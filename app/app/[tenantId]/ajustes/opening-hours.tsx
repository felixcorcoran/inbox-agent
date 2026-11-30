"use client";

import { useState } from "react";

import { Button, Notice } from "@/components/ui";
import { explain } from "@/lib/api/messages";
import {
  useOpeningHours,
  useSaveOpeningHours,
  type Interval,
} from "@/lib/api/queries";
import { WEEKDAYS, hhmm } from "@/lib/format";

type Draft = { opens: string; closes: string }[][]; // index 0 = Monday

function toDraft(intervals: Interval[]): Draft {
  const week: Draft = WEEKDAYS.map(() => []);
  for (const i of intervals)
    week[i.weekday - 1]!.push({ opens: hhmm(i.opens), closes: hhmm(i.closes) });
  return week;
}

function toIntervals(draft: Draft): Interval[] {
  return draft.flatMap((day, index) =>
    day.map((i) => ({ weekday: index + 1, opens: i.opens, closes: i.closes })),
  );
}

export function OpeningHours({
  tenantId,
  isOwner,
}: {
  tenantId: string;
  isOwner: boolean;
}) {
  const hours = useOpeningHours(tenantId);
  // Lives here, not in the editor: saving remounts the editor (see its key),
  // and the confirmation must survive that.
  const save = useSaveOpeningHours(tenantId);

  return (
    <section aria-labelledby="hours" className="flex flex-col gap-3">
      <h2 id="hours" className="text-lg font-semibold">
        Horario
      </h2>
      {hours.data && (
        // Keyed by the saved week, so the editor starts again from what was saved.
        <WeekEditor
          key={JSON.stringify(hours.data.intervals)}
          isOwner={isOwner}
          saved={hours.data.intervals}
          save={save}
        />
      )}
    </section>
  );
}

function WeekEditor({
  isOwner,
  saved,
  save,
}: {
  isOwner: boolean;
  saved: Interval[];
  save: ReturnType<typeof useSaveOpeningHours>;
}) {
  const [draft, setDraft] = useState<Draft>(() => toDraft(saved));

  function change(next: Draft) {
    setDraft(next);
    save.reset(); // an edit hides the last "saved" or error message
  }

  function update(
    day: number,
    index: number,
    field: "opens" | "closes",
    value: string,
  ) {
    change(
      draft.map((intervals, d) =>
        d !== day
          ? intervals
          : intervals.map((i, n) =>
              n === index ? { ...i, [field]: value } : i,
            ),
      ),
    );
  }

  function add(day: number) {
    const last = draft[day]!.at(-1);
    const interval = last
      ? {
          opens: last.closes,
          closes: last.closes < "20:00" ? "20:00" : "23:00",
        }
      : { opens: "10:00", closes: "14:00" };
    change(
      draft.map((intervals, d) =>
        d === day ? [...intervals, interval] : intervals,
      ),
    );
  }

  function remove(day: number, index: number) {
    change(
      draft.map((intervals, d) =>
        d === day ? intervals.filter((_, n) => n !== index) : intervals,
      ),
    );
  }

  function copyToNextDay(day: number) {
    change(
      draft.map((intervals, d) =>
        d === day + 1 ? [...draft[day]!] : intervals,
      ),
    );
  }

  function submit() {
    save.mutate(toIntervals(draft));
  }

  return (
    <div className="flex flex-col gap-3">
      <ul className="flex flex-col divide-y divide-line rounded-lg border border-line">
        {WEEKDAYS.map((name, day) => (
          <li key={name} className="flex flex-wrap items-start gap-3 px-4 py-3">
            <span className="w-24 pt-2.5 font-medium">{name}</span>
            <div className="flex flex-1 flex-col gap-2">
              {draft[day]!.length === 0 && (
                <span className="pt-2.5 text-muted">Cerrado</span>
              )}
              {draft[day]!.map((interval, index) => (
                <div key={index} className="flex flex-wrap items-center gap-2">
                  {isOwner ? (
                    <>
                      <input
                        type="time"
                        step={300}
                        aria-label={`${name}, tramo ${index + 1}: abre`}
                        value={interval.opens}
                        onChange={(e) =>
                          update(day, index, "opens", e.target.value)
                        }
                        className="min-h-11 rounded-lg border border-line bg-background px-2"
                      />
                      <span aria-hidden>–</span>
                      <input
                        type="time"
                        step={300}
                        aria-label={`${name}, tramo ${index + 1}: cierra`}
                        value={interval.closes}
                        onChange={(e) =>
                          update(day, index, "closes", e.target.value)
                        }
                        className="min-h-11 rounded-lg border border-line bg-background px-2"
                      />
                      <Button
                        variant="secondary"
                        onClick={() => remove(day, index)}
                        aria-label={`Quitar el tramo ${index + 1} del ${name.toLowerCase()}`}
                      >
                        Quitar
                      </Button>
                    </>
                  ) : (
                    <span className="pt-2.5">
                      {interval.opens} – {interval.closes}
                    </span>
                  )}
                </div>
              ))}
              {isOwner && (
                <div className="flex flex-wrap gap-x-4">
                  {draft[day]!.length < 4 && (
                    <button
                      type="button"
                      onClick={() => add(day)}
                      className="min-h-11 text-sm underline"
                    >
                      {draft[day]!.length === 0
                        ? "Abrir este día"
                        : "Añadir otro tramo"}
                    </button>
                  )}
                  {draft[day]!.length > 0 && day < WEEKDAYS.length - 1 && (
                    <button
                      type="button"
                      onClick={() => copyToNextDay(day)}
                      className="min-h-11 text-sm underline"
                    >
                      Copiar al {WEEKDAYS[day + 1]!.toLowerCase()}
                    </button>
                  )}
                </div>
              )}
            </div>
          </li>
        ))}
      </ul>
      {save.isError && <Notice tone="error">{explain(save.error)}</Notice>}
      {save.isSuccess && <Notice tone="success">Horario guardado.</Notice>}
      {isOwner && (
        <div>
          <Button onClick={submit} disabled={save.isPending}>
            {save.isPending ? "Guardando…" : "Guardar horario"}
          </Button>
        </div>
      )}
    </div>
  );
}
