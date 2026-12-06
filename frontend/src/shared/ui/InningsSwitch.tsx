"use client";

import { cn } from "@/shared/lib/cn";

export interface InningsOption {
  innings_no: number;
  label: string;
  score: string;
}

/** Segmented control to pick an innings. */
export function InningsSwitch({
  options,
  value,
  onChange,
}: {
  options: InningsOption[];
  value: number;
  onChange: (inningsNo: number) => void;
}) {
  return (
    <div role="tablist" aria-label="Innings" className="grid auto-cols-fr grid-flow-col gap-1 rounded-lg border border-line bg-surface p-1">
      {options.map((o) => {
        const active = o.innings_no === value;
        return (
          <button
            key={o.innings_no}
            role="tab"
            type="button"
            aria-selected={active}
            onClick={() => onChange(o.innings_no)}
            className={cn(
              "min-w-0 rounded-md px-3 py-1.5 text-left transition-colors focus-visible:ring-2 focus-visible:ring-brand focus-visible:outline-none",
              active ? "bg-brand-soft text-brand" : "text-muted hover:bg-surface-2",
            )}
          >
            <span className="block text-xs font-semibold">{o.label}</span>
            <span className="tabular block text-sm font-black">{o.score}</span>
          </button>
        );
      })}
    </div>
  );
}
