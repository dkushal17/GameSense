"use client";

import type { Partnership } from "@/entities";
import { Card, CardHeader } from "@/shared/ui/Card";
import { pickInnings, useMatchStore } from "@/stores/matchStore";

const ORDINALS = ["1st", "2nd", "3rd", "4th", "5th", "6th", "7th", "8th", "9th", "10th"];

/** Partnerships for the selected innings as split bars (B5). */
export function Partnerships() {
  const scorecard = useMatchStore((s) => s.scorecard);
  const selected = useMatchStore((s) => s.selectedInnings);
  const innings = scorecard ? pickInnings(scorecard.innings, selected) : null;
  if (!innings || innings.partnerships.length === 0) return null;
  return <PartnershipList partnerships={innings.partnerships} />;
}

export function PartnershipList({ partnerships }: { partnerships: Partnership[] }) {
  const longest = Math.max(1, ...partnerships.map((p) => p.runs));
  return (
    <Card className="min-w-0 rounded-xl shadow-none">
      <CardHeader
        title="Partnerships"
        className="flex-wrap [&_h2]:font-display [&_h2]:text-[22px] [&_h2]:leading-7 [&_h2]:font-bold [&_h2]:normal-case [&_h2]:text-text"
        aside={
          <span className="flex items-center gap-3 text-[11px] text-muted">
            <span className="flex items-center gap-1">
              <span className="size-2 rounded-full bg-brand" /> first batter
            </span>
            <span className="flex items-center gap-1">
              <span className="size-2 rounded-full bg-brand-2" /> second
            </span>
          </span>
        }
      />
      <ol className="divide-y divide-line px-4 pb-2">
        {partnerships.map((p) => (
          <PartnershipBar key={`${p.wicket_number}-${p.batter_a.id}-${p.batter_b.id}`} p={p} longest={longest} />
        ))}
      </ol>
    </Card>
  );
}

export function PartnershipBar({ p, longest }: { p: Partnership; longest: number }) {
  const width = Math.max((p.runs / longest) * 100, 6);
  const label = `${ORDINALS[p.wicket_number - 1] ?? `${p.wicket_number}th`} wicket`;
  return (
    <li className="py-2.5" data-testid="partnership">
      <div className="mb-1 flex items-baseline justify-between gap-2 text-xs">
        <span className="font-semibold text-muted">
          {label}
          {p.is_unbroken && <span className="ml-1.5 rounded bg-brand/15 px-1.5 py-0.5 text-[10px] font-bold text-brand">*unbroken</span>}
        </span>
        <span className="tabular">
          <span className="font-bold">{p.runs}</span> <span className="text-muted">({p.balls}b · RR {p.run_rate})</span>
        </span>
      </div>
      <div
        className="flex h-2.5 overflow-hidden rounded-full bg-surface-3"
        style={{ width: `${width}%` }}
        role="img"
        aria-label={`${p.batter_a.name} ${p.batter_a.runs} runs, ${p.batter_b.name} ${p.batter_b.runs} runs`}
      >
        <span data-testid="share-a" className="h-full bg-brand" style={{ width: `${p.batter_a.share_pct}%` }} />
        <span data-testid="share-b" className="h-full bg-brand-2" style={{ width: `${p.batter_b.share_pct}%` }} />
      </div>
      <div className="tabular mt-1 flex justify-between gap-2 text-xs">
        <span className="truncate">
          {p.batter_a.name} <span className="font-bold">{p.batter_a.runs}</span>
          <span className="text-muted">({p.batter_a.balls})</span>
        </span>
        <span className="truncate text-right">
          {p.batter_b.name} <span className="font-bold">{p.batter_b.runs}</span>
          <span className="text-muted">({p.batter_b.balls})</span>
        </span>
      </div>
      {p.extras > 0 && <p className="tabular mt-1 text-[11px] text-muted">{p.extras} {p.extras === 1 ? "extra" : "extras"}</p>}
    </li>
  );
}
