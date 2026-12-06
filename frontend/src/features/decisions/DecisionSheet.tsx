"use client";

import { useEffect, useRef, useState } from "react";

import type { Decision, DecisionFactor, Decisions } from "@/entities";
import type { RestClient } from "@/shared/api/rest";
import { cn } from "@/shared/lib/cn";
import { Skeleton } from "@/shared/ui/Skeleton";

import { ROLE_LABEL, STANCE, ballName, rank, sampleText } from "./model";
import { useDecisions } from "./useDecisions";
import { BatterVisual, BowlerVisual, CaptainVisual, SourceTag } from "./Visuals";

/** Explanations for one ball, in a sheet (bottom on phones, side panel from `sm`). */
export function DecisionSheet({
  matchId,
  ball,
  onClose,
  client,
}: {
  matchId: string;
  ball: number;
  onClose: () => void;
  client?: RestClient;
}) {
  const { data, error } = useDecisions(matchId, ball, client);
  const closeButton = useRef<HTMLButtonElement>(null);
  useEffect(() => {
    closeButton.current?.focus();
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);
  const first = data?.decisions[0]; // any decision gives the ball's name
  return (
    <div className="fixed inset-0 z-50" data-testid="decision-layer">
      <button type="button" aria-label="Close" className="absolute inset-0 animate-fade-in bg-black/40" onClick={onClose} tabIndex={-1} />
      <div
        role="dialog"
        aria-modal="true"
        aria-label="Why this decision"
        className="absolute inset-x-0 bottom-0 flex max-h-[88dvh] animate-sheet-up flex-col rounded-t-xl border border-line bg-surface sm:inset-y-0 sm:right-0 sm:left-auto sm:max-h-none sm:w-[28rem] sm:animate-panel-in sm:rounded-none"
        data-testid="decision-sheet"
      >
        <div className="flex items-center justify-between gap-3 border-b border-line px-4 py-3">
          <div>
            <p className="text-[11px] font-semibold tracking-wide text-muted uppercase">Why this decision</p>
            <p className="font-bold">{first ? ballName(first) : ball === 0 ? "Toss" : "…"}</p>
          </div>
          <button ref={closeButton} type="button" onClick={onClose} className="rounded-full px-3 py-1.5 text-sm font-semibold hover:bg-surface-2">
            Close
          </button>
        </div>
        <div className="flex-1 overflow-y-auto px-4 py-4">
          {error && !data && <p role="alert" className="text-sm text-wicket">{error}</p>}
          {!data && !error && <Skeleton className="h-64 w-full rounded-xl" />}
          {data && data.decisions.length === 0 && (
            <p className="text-sm text-muted" data-testid="decision-gone">
              This ball has not been replayed yet, so there is nothing to explain.
            </p>
          )}
          {data && data.decisions.length > 0 && <BallExplanations data={data} matchId={matchId} />}
        </div>
      </div>
    </div>
  );
}

export function BallExplanations({ data, matchId, onField = false }: { data: Decisions; matchId: string; onField?: boolean }) {
  const ordered = [...data.decisions].sort((a, b) => rank(a) - rank(b));
  const [picked, setPicked] = useState(ordered[0]?.decision_id);
  const current = ordered.find((d) => d.decision_id === picked) ?? ordered[0]!;
  return (
    <div className="space-y-4">
      {data.decisions.length > 1 && (
        <div role="tablist" aria-label="Decisions on this ball" className="-mx-1 flex gap-1 overflow-x-auto px-1">
          {ordered.map((d) => (
            <button
              key={d.decision_id}
              type="button"
              role="tab"
              aria-selected={d.decision_id === current.decision_id}
              onClick={() => setPicked(d.decision_id)}
              className={cn(
                "shrink-0 rounded-full px-3 py-1.5 text-xs font-semibold",
                d.decision_id === current.decision_id ? "bg-text text-bg" : "bg-surface-2 text-muted hover:text-text",
              )}
            >
              {ROLE_LABEL[d.role]}: {kindLabel(d.kind)}
            </button>
          ))}
        </div>
      )}
      <DecisionDetail key={current.decision_id} decision={current} data={data} matchId={matchId} onField={onField} />
    </div>
  );
}

export function kindLabel(kind: string): string {
  const s = kind.replaceAll("_", " ");
  return s.charAt(0).toUpperCase() + s.slice(1);
}

function Section({ title, tag, children, testId }: { title: string; tag: React.ComponentProps<typeof SourceTag>["kind"]; children: React.ReactNode; testId?: string }) {
  return (
    <section className="space-y-1.5" data-testid={testId}>
      <div className="flex items-center gap-1.5">
        <h3 className="text-[11px] font-semibold tracking-wide text-muted uppercase">{title}</h3>
        <SourceTag kind={tag} />
      </div>
      {children}
    </section>
  );
}

function List({ items }: { items: string[] }) {
  return (
    <ul className="list-disc space-y-1 pl-5 text-sm">
      {items.map((t) => (
        <li key={t}>{t}</li>
      ))}
    </ul>
  );
}

export function DecisionDetail({
  decision: d,
  data,
  matchId,
  onField = false,
}: {
  decision: Decision;
  data: Decisions;
  matchId: string;
  onField?: boolean;
}) {
  const [open, setOpen] = useState(false);
  return (
    <article className="space-y-4" data-testid="decision-detail" data-role={d.role} data-kind={d.kind}>
      <header>
        <p className="text-xs font-semibold text-muted">
          {ROLE_LABEL[d.role]} · {d.actor_name}
        </p>
        <h2 className="text-lg leading-snug font-bold">{d.title}</h2>
      </header>

      <Section title="Before the decision" tag="observed" testId="decision-situation">
        <p className="text-sm">{d.pre_decision_situation}</p>
      </Section>

      <div className="rounded-xl border border-line p-3">
        {d.role === "batter" && <BatterVisual decision={d} data={data} matchId={matchId} fieldLink={!onField} />}
        {d.role === "bowler" && <BowlerVisual decision={d} />}
        {d.role === "captain" && <CaptainVisual decision={d} />}
      </div>

      <Section title="What may explain it" tag="inference" testId="decision-why">
        <List items={d.supporting_factors} />
        {d.verified_intent_statement ? (
          <p className="text-sm">In their words: “{d.verified_intent_statement}”</p>
        ) : (
          <p className="text-[11px] text-faint">A reading of the situation, not the player&apos;s own reason.</p>
        )}
      </Section>

      <Section title="Historical support" tag="historical" testId="decision-history">
        <List items={d.historical_evidence} />
        <p className="text-[11px] text-faint">Only figures from at least {data.min_historical_sample} earlier deliveries or innings count.</p>
      </Section>

      <Section title="Trade-offs" tag="inference">
        <List items={d.trade_offs} />
      </Section>

      <Section title="What happened" tag="observed" testId="decision-outcome">
        <p className="text-sm">{d.immediate_observed_outcome}</p>
        <p className="text-[11px] text-faint">{d.outcome_quality_note}</p>
      </Section>

      <div>
        <button
          type="button"
          aria-expanded={open}
          onClick={() => setOpen((v) => !v)}
          className="text-sm font-semibold text-brand underline-offset-2 hover:underline"
          data-testid="evidence-toggle"
        >
          {open ? "Hide evidence" : `Show evidence (${d.factors.length} factors)`}
        </button>
        {open && <Evidence decision={d} />}
      </div>
    </article>
  );
}

function Evidence({ decision: d }: { decision: Decision }) {
  return (
    <div className="mt-3 space-y-3" data-testid="evidence">
      <ul className="divide-y divide-line rounded-xl border border-line">
        {d.factors.map((f) => (
          <FactorRow key={f.key} f={f} />
        ))}
      </ul>
      {d.evidence.length > 0 && (
        <div>
          <p className="text-[11px] font-semibold tracking-wide text-muted uppercase">Detected from</p>
          <List items={d.evidence} />
        </div>
      )}
      {d.insufficient_data_notes.length > 0 && (
        <div>
          <p className="text-[11px] font-semibold tracking-wide text-muted uppercase">Missing or too little data</p>
          <List items={d.insufficient_data_notes} />
        </div>
      )}
    </div>
  );
}

function FactorRow({ f }: { f: DecisionFactor }) {
  const stance = STANCE[f.stance];
  const n = sampleText(f);
  return (
    <li className="p-3 text-sm" data-testid="factor" data-stance={f.stance} data-historical={f.is_historical || undefined}>
      <div className="flex flex-wrap items-center gap-1.5">
        <span className="font-semibold">{f.label}</span>
        <span className={cn("rounded-full px-2 py-0.5 text-[11px] font-semibold", stance.tone)}>{stance.label}</span>
        {n && <span className="tabular text-[11px] text-muted">{n}</span>}
      </div>
      <p className="mt-1 text-muted">{f.summary}</p>
      <p className="mt-0.5 text-[11px] text-faint">{f.is_historical ? "From earlier matches" : "From this match"}</p>
    </li>
  );
}
