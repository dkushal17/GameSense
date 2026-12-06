"use client";

import { useEffect, useRef, useState } from "react";

import type { Alert, Ball, FieldBall, FieldView, PressureBand } from "@/entities";
import { api, type RestClient } from "@/shared/api/rest";
import { cn } from "@/shared/lib/cn";
import { notifyIfHidden } from "@/shared/lib/notify";
import { bandColor } from "@/shared/lib/pressure";
import { CloseIcon } from "@/shared/ui/icons";
import { useMatchStore } from "@/stores/matchStore";
import { enabledAlerts, isFollowed, type SettingsValues, useHydrateSettings, useSettings } from "@/stores/settingsStore";

import { outcomeLabel } from "./geometry";
import { Ground, MarkerIcon } from "./Ground";

export interface BallShot {
  /** The live delivery, as the feed shows it. */
  delivery: Ball;
  view: FieldView;
  /** Its Field View entry; `null` for a wide (not faced, so no shot). */
  ball: FieldBall | null;
}

/** Whether this ball pops up under the user's settings (B9, P6.1). */
export function popsUp(delivery: Pick<Ball, "alerts">, matchId: string, s: SettingsValues): boolean {
  if (!isFollowed(s, matchId) || s.popupMode === "off") return false;
  return s.popupMode === "every" || enabledAlerts(delivery.alerts, s.alertTypes).length > 0;
}

/**
 * The newest live ball on the ground, or `null`. History (snapshot, resync) never
 * shows; each `(match, seq)` shows once; it vanishes when the next ball is played
 * (or after `showMs` if explicitly provided, or when closed). Settings pick which balls show (B9).
 */
export function useBallShot(
  matchId: string,
  client: RestClient = api,
  showMs: number | null = null,
): { shot: BallShot | null; close: () => void } {
  const latest = useMatchStore((s) => s.latest);
  const [shot, setShot] = useState<BallShot | null>(null);
  const [hidden, setHidden] = useState<number | null>(null);
  const shown = useRef<string | null>(null);
  const settings = useSettings();
  useHydrateSettings();

  useEffect(() => {
    if (!latest) {
      shown.current = null; // a restart replays the match: its balls may show again
      return;
    }
    const key = `${matchId}:${latest.seq}`;
    const s = useSettings.getState();
    if (shown.current === key || !popsUp(latest, matchId, s)) return;
    const alerts = enabledAlerts(latest.alerts, s.alertTypes);
    if (alerts.length) notifyIfHidden(s.notify, alerts[0].title, `${latest.label} · ${alerts.map((a) => a.text).join(" · ")}`, key);
    let current = true;
    client
      .getFieldView(matchId, { innings: latest.innings_no })
      .then((view) => {
        const ball = view.balls.find((b) => b.seq === latest.seq) ?? null;
        if (!current) return;
        shown.current = key;
        setShot({ delivery: latest, view, ball });
      })
      .catch(() => undefined); // the pop-up is extra: the feed still shows the ball
    const timer = showMs && showMs > 0 ? setTimeout(() => setHidden(latest.seq), showMs) : null;
    return () => {
      current = false;
      if (timer) clearTimeout(timer);
    };
  }, [latest, matchId, client, showMs]);

  const visible =
    shot && latest && shot.delivery.seq === latest.seq && hidden !== latest.seq && popsUp(latest, matchId, settings);
  return { shot: visible ? shot : null, close: () => latest && setHidden(latest.seq) };
}

/** Per-ball Field View: this delivery alone on a small ground, clubbed with the live ball row (B7). */
export function ShotPopup({
  matchId,
  client,
  showMs = null,
}: {
  matchId: string;
  client?: RestClient;
  showMs?: number | null;
}) {
  const { shot, close } = useBallShot(matchId, client, showMs);
  return (
    <div role="status" aria-live="polite" className="w-full max-w-[260px]" data-testid="shot-popup-region">
      {shot && <Card key={shot.delivery.seq} shot={shot} showMs={showMs} onClose={close} />}
    </div>
  );
}

function Card({ shot, showMs, onClose }: { shot: BallShot; showMs: number | null; onClose: () => void }) {
  const { ball, delivery, view } = shot;
  const bands = useMatchStore((s) => s.detail?.insights?.pressure_bands) ?? [];
  const types = useSettings((s) => s.alertTypes);
  const alerts = enabledAlerts(delivery.alerts, types);
  // A wide is not in the Field View's balls: take the hand from the innings' batters.
  const leftHanded = ball?.left_handed ?? view.batters.find((b) => b.name === delivery.batter)?.left_handed ?? false;
  const one: FieldView = { ...view, balls: ball ? [ball] : [], zone_totals: [] };
  const zone = !ball
    ? "No shot"
    : ball.placed
      ? ball.zone_name
      : ball.outcome === "wicket"
        ? "At the stumps"
        : null;
  return (
    <div
      className="relative animate-slide-in overflow-hidden rounded-xl border border-line bg-surface p-2.5"
      data-testid="shot-popup"
      data-seq={delivery.seq}
      data-outcome={ball?.outcome ?? "extra"}
    >
      {alerts.length > 0 && <Badges alerts={alerts} bands={bands} />}
      <Ground
        view={one}
        hand={leftHanded ? "left" : "right"}
        highlight={delivery.seq}
        newest={delivery.seq}
        selectedZone={ball?.ground_zone ?? null}
        onSelectZone={() => undefined}
        compact
      />
      <p className="mt-1.5 flex items-center justify-center gap-1.5 text-sm font-bold" data-testid="shot-popup-outcome">
        <span className="tabular text-[11px] font-semibold text-faint">{delivery.label}</span>
        {ball ? (
          <>
            <MarkerIcon outcome={ball.outcome} />
            {outcomeLabel(ball)}
          </>
        ) : (
          extraLabel(delivery)
        )}
        {zone && <span className="truncate text-xs font-semibold text-muted">· {zone}</span>}
      </p>
      {alerts.map((a) =>
        a.type === "pressure" ? (
          <PressureLine
            key={a.type}
            title={a.title}
            text={withoutTitle(a.text, a.title)}
            color={bandColor(bands, bandName(a.title, bands))}
          />
        ) : DETAILED.has(a.type) ? (
          <p key={a.type} className="mt-1 line-clamp-2 text-center text-[11px] text-muted" data-testid="shot-popup-detail" data-type={a.type}>
            {a.text}
          </p>
        ) : null,
      )}
      <button
        type="button"
        onClick={onClose}
        aria-label="Close shot"
        className="absolute top-1.5 right-1.5 inline-flex size-7 items-center justify-center rounded-full text-faint hover:bg-surface-2 hover:text-text"
      >
        <CloseIcon width={14} height={14} />
      </button>
      {showMs && showMs > 0 ? (
        <span
          aria-hidden
          className="absolute bottom-0 left-0 h-0.5 w-full origin-left bg-brand/60"
          style={{ animation: `drain ${showMs}ms linear forwards` }}
        />
      ) : null}
    </div>
  );
}

/** Alerts whose text adds to the outcome line (a four or six says it all). */
const DETAILED = new Set(["wicket", "fifty", "hundred", "five_for"]);

const BADGE: Record<string, { label: string; className: string }> = {
  wicket: { label: "Wicket", className: "bg-wicket" },
  four: { label: "Four", className: "bg-four" },
  six: { label: "Six", className: "bg-six" },
  fifty: { label: "Fifty", className: "bg-brand" },
  hundred: { label: "Hundred", className: "bg-brand" },
  five_for: { label: "Five-for", className: "bg-brand" },
};

/** One badge per switched-on alert; pressure takes its band's colour. */
export function badgeLabel(alert: Pick<Alert, "type" | "title">, bands: PressureBand[]): string {
  if (alert.type === "pressure") return `${bandName(alert.title, bands) || "High"} pressure`;
  return BADGE[alert.type]?.label ?? alert.title;
}

function Badges({ alerts, bands }: { alerts: Alert[]; bands: PressureBand[] }) {
  return (
    <p className="mb-1.5 flex flex-wrap gap-1 pr-7" data-testid="shot-popup-badges">
      {alerts.map((a) => (
        <span
          key={a.type}
          className={cn(
            "rounded px-1.5 py-0.5 text-[10px] font-black tracking-wider text-white uppercase",
            BADGE[a.type]?.className ?? "bg-brand",
          )}
          style={a.type === "pressure" ? { background: bandColor(bands, bandName(a.title, bands)) } : undefined}
          data-testid="shot-popup-badge"
          data-type={a.type}
        >
          {badgeLabel(a, bands)}
        </span>
      ))}
    </p>
  );
}

/** A delivery the batter did not face (a wide), named from its feed chip. */
export function extraLabel(delivery: Pick<Ball, "chip" | "runs">): string {
  const runs = delivery.runs > 1 ? ` (${delivery.runs})` : "";
  return `${delivery.chip.includes("wd") ? "Wide" : "Extra"}${runs}`;
}

/** The band a pressure alert names ("Pressure High" -> "High"); "" if none matches. */
export function bandName(title: string, bands: PressureBand[]): string {
  return bands.find((b) => title.endsWith(b.name))?.name ?? "";
}

function PressureLine({ title, text, color }: { title: string; text: string; color: string }) {
  return (
    <div
      className="mt-2 rounded-lg border-l-4 bg-surface-2 px-2 py-1 text-left"
      style={{ borderLeftColor: color }}
      data-testid="shot-popup-pressure"
    >
      <p className="flex items-center gap-1.5 text-xs font-bold">
        <span className="size-2 shrink-0 rounded-full" style={{ background: color }} aria-hidden />
        {title}
      </p>
      <p className="line-clamp-2 text-[11px] text-muted">{text}</p>
    </div>
  );
}

/** "Pressure High: 2 dots in a row" -> "2 dots in a row" (the title is shown above it). */
export function withoutTitle(text: string, title: string): string {
  return text.startsWith(`${title}:`) ? text.slice(title.length + 1).trim() : text;
}
