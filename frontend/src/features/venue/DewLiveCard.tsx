"use client";

import Link from "next/link";
import { useState } from "react";

import type { RestClient } from "@/shared/api/rest";
import { cn } from "@/shared/lib/cn";
import { BAND_COLOR, formatIstTime, useDewImpact } from "./DewImpactPanel";

export type DewBandLevel = "Low" | "Medium" | "High";

export const DEW_BAND_LEVELS: readonly DewBandLevel[] = ["Low", "Medium", "High"];

interface ScenarioCopy {
  headline: string;
  compactSummary: string;
  trigger: string;
  effects: readonly { label: string; detail: string }[];
}

export const DEW_SCENARIO_GUIDE: Record<DewBandLevel, ScenarioCopy> = {
  Low: {
    headline: "Dry ball & outfield — standard grip and balance",
    compactSummary: "Dry seam grips for spinners & cutters; normal outfield pace with no wet-ball edge for batters.",
    trigger: "Score 0–1 (temp–dew spread > 5°C or daytime / breezy)",
    effects: [
      { label: "Spinners", detail: "Dry seam bites cleanly into the surface; loop and turn hold normally." },
      { label: "Pace & cutters", detail: "Conventional swing and slower cutters retain surface friction." },
      { label: "Outfield", detail: "Dry turf keeps boundary pace true with steady footing for fielders." },
      { label: "Batting", detail: "No moisture-driven batting advantage; chase depends on pitch & pressure." },
    ],
  },
  Medium: {
    headline: "Borderline cooling — early dampness possible late",
    compactSummary: "Spread nears 2–5°C: seam tackiness can soften late, hard lengths stay safer, and outfield slightly quickens.",
    trigger: "Score 2–3 (temp–dew spread 2–5°C or evening near condensation)",
    effects: [
      { label: "Spinners", detail: "Mild surface film can reduce seam tackiness; bowlers check grip often." },
      { label: "Pace & cutters", detail: "Cutters grip less evenly; hard lengths and straight yorkers stay safer." },
      { label: "Outfield", detail: "Light moisture begins quickening shots across grass toward the rope." },
      { label: "Batting", detail: "Ball can start coming on truer, though on-field dew still needs visual proof." },
    ],
  },
  High: {
    headline: "High moisture risk — slick ball favours batters",
    compactSummary: "Wet ball slips for spinners & cutters skid on; wet grass speeds boundaries and eases batting timing.",
    trigger: "Score 4–5 (temp–dew spread ≤ 2°C with calm wind at night)",
    effects: [
      { label: "Spinners", detail: "Wet ball slips from fingers, reducing turn, drift, and length control." },
      { label: "Pace & cutters", detail: "Reduced leather friction makes cutters skid; seamers lean on yorkers." },
      { label: "Outfield", detail: "Heavy dew accelerates the ball cleanly to boundaries and raises slip risk." },
      { label: "Batting", detail: "Skiddy, true bounce eases timing under lights and tilts chase conditions." },
    ],
  },
};

export function toDewBandLevel(category: string): DewBandLevel {
  if (category === "High") return "High";
  if (category === "Moderate" || category === "Medium") return "Medium";
  return "Low";
}

function bandColorForLevel(level: DewBandLevel): string {
  return level === "Medium" ? BAND_COLOR.Moderate : BAND_COLOR[level];
}

/** Interactive Low / Medium / High guide used both on Venue tab and in header Dew strip. */
export function DewScenarioGuide({
  liveCategory,
  compact = false,
  headerAction,
}: {
  liveCategory: string;
  compact?: boolean;
  headerAction?: React.ReactNode;
}) {
  const normalizedLive = toDewBandLevel(liveCategory);
  const [selected, setSelected] = useState<DewBandLevel | null>(null);
  const shown = selected ?? normalizedLive;
  const copy = DEW_SCENARIO_GUIDE[shown];
  const color = bandColorForLevel(shown);

  return (
    <div className="space-y-2" data-testid="dew-scenario-guide">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap items-center gap-2">
          <span className="text-[11px] font-semibold tracking-wide text-muted uppercase">
            {compact ? "Dew" : "What happens at each dew level"}
          </span>
          <div
            className="inline-flex rounded-lg border border-line bg-surface-2 p-0.5"
            role="group"
            aria-label="Compare dew risk levels"
          >
            {DEW_BAND_LEVELS.map((level) => {
              const active = shown === level;
              const isLive = normalizedLive === level;
              const dotColor = bandColorForLevel(level);
              return (
                <button
                  key={level}
                  type="button"
                  data-testid={`dew-level-tab-${level.toLowerCase()}`}
                  aria-pressed={active}
                  onClick={() => setSelected(level === normalizedLive ? null : level)}
                  className={cn(
                    "inline-flex items-center gap-1 rounded-md px-2 py-0.5 text-[11px] font-semibold transition-colors",
                    active ? "bg-surface text-text shadow-xs" : "text-muted hover:text-text",
                  )}
                >
                  <span className="size-1.5 rounded-full" style={{ background: dotColor }} aria-hidden />
                  <span>{level}</span>
                  {isLive && (
                    <span className="rounded bg-brand-soft px-1 text-[9px] font-bold text-brand">
                      Now
                    </span>
                  )}
                </button>
              );
            })}
          </div>
        </div>
        {headerAction}
      </div>

      <div
        className="rounded-lg border border-line bg-surface-2/80 px-2.5 py-2 transition-colors"
        data-testid="dew-scenario-body"
        data-level={shown}
      >
        <p className="text-xs font-bold" style={{ color }}>
          Dew {shown}: {copy.headline}
        </p>
        {compact ? (
          <p className="mt-0.5 text-[11px] leading-snug text-muted">{copy.compactSummary}</p>
        ) : (
          <>
            <p className="mt-0.5 text-[11px] text-faint">{copy.trigger}</p>
            <ul className="mt-2 grid gap-1.5 text-xs sm:grid-cols-2">
              {copy.effects.map((e) => (
                <li key={e.label} className="leading-snug text-muted">
                  <span className="font-semibold text-text">{e.label}:</span> {e.detail}
                </li>
              ))}
            </ul>
          </>
        )}
      </div>
    </div>
  );
}

/** Compact live Dew strip mounted right under Win chance & Pressure in the scoreboard header. */
export function DewLiveCard({
  matchId,
  client,
  compact = true,
}: {
  matchId: string;
  client?: RestClient;
  compact?: boolean;
}) {
  const { data, missing, error } = useDewImpact(matchId, client);
  if (missing || error || !data) return null;

  const tz = data.weather_metadata.timezone || "Asia/Kolkata";
  const level = toDewBandLevel(data.category);
  const color = bandColorForLevel(level);

  return (
    <section
      aria-label="Live dew impact guide"
      data-testid="dew-live-card"
      className="min-w-0 rounded-xl border border-line bg-surface p-2.5 sm:p-3"
    >
      <DewScenarioGuide
        liveCategory={data.category}
        compact={compact}
        headerAction={
          <div className="flex items-center gap-2">
            <span
              className="tabular hidden text-[11px] font-semibold sm:inline"
              style={{ color }}
              data-testid="dew-live-category"
              title={`${formatIstTime(data.match_timestamp, tz)} IST · ${data.observations_status}`}
            >
              {level}
              {data.score !== null ? ` (${data.score}/${data.max_score})` : ""}
            </span>
            <Link
              href={`/matches/${matchId}/venue#dew-impact`}
              data-testid="dew-full-analysis-btn"
              className="inline-flex shrink-0 items-center rounded-lg border border-brand bg-brand-soft px-2.5 py-1 text-[11px] font-bold text-brand transition-colors hover:bg-brand hover:text-on-brand"
            >
              Full analysis
            </Link>
          </div>
        }
      />
    </section>
  );
}
