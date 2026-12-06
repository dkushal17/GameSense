import type { InningsReport } from "@/entities";
import { SHARE_CARD } from "@/shared/lib/config";

/**
 * What the share image says (A4, PA.5). Only scorecard-level facts: names, scores,
 * phases and win-chance swings. Never the commentary text, which is local-only (ADR 0009).
 */
export interface CardContent {
  heading: string;
  team: string;
  total: string;
  outcome: string;
  phases: string[];
  batter: string | null;
  bowler: string | null;
  turningPoint: { line: string; change: number } | null;
  pressure: string | null;
  footer: string;
}

const PHASES: Record<string, string> = { powerplay: "Powerplay", middle: "Middle overs", death: "Death overs" };

export function cardContent(report: InningsReport): CardContent {
  const s = report.summary;
  const bat = report.top_batters[0];
  const bowl = report.top_bowlers[0];
  const { peak, high_pct, high_bands } = report.pressure;
  const biggest = [...report.turning_points].sort((a, b) => Math.abs(b.change_pct) - Math.abs(a.change_pct))[0];
  return {
    heading: `${report.innings_no === 1 ? "1st" : "2nd"} innings report`,
    team: s.batting_team.name,
    total: `${s.runs}/${s.wickets} (${s.overs} ov)`,
    outcome: s.outcome,
    phases: report.phases
      .filter((p) => p.overs !== "0.0")
      .map((p) => `${PHASES[p.name] ?? p.name}: ${p.runs}/${p.wickets} · RR ${p.run_rate ?? "—"}`),
    batter: bat ? `Top batter: ${bat.name} ${bat.runs}${bat.is_out ? "" : "*"} (${bat.balls})` : null,
    bowler: bowl ? `Top bowler: ${bowl.name} ${bowl.wickets}/${bowl.runs} (${bowl.overs})` : null,
    turningPoint: biggest
      ? {
          line: `Turning point ${biggest.label}: ${biggest.bowler} to ${biggest.batter}, ${biggest.score}`,
          change: biggest.change_pct,
        }
      : null,
    pressure: peak
      ? `Pressure peak ${peak.pi} (${peak.band}) after ${peak.overs} ov` +
        (high_pct === null ? "" : ` · ${high_pct}% of balls in ${high_bands.join("/")}`)
      : null,
    footer: "GameSense · Match replay",
  };
}

export function fileName(report: InningsReport): string {
  const team = report.summary.batting_team.short_name.toLowerCase().replace(/[^a-z0-9]+/g, "-");
  return `innings-${report.innings_no}-${team}-report.png`;
}

/** Draws the card; returns the canvas (any 2D canvas, so tests can pass a fake). */
export function drawCard(content: CardContent, canvas: HTMLCanvasElement): HTMLCanvasElement {
  const { width, height, padding, font, colors } = SHARE_CARD;
  canvas.width = width;
  canvas.height = height;
  const ctx = canvas.getContext("2d");
  if (!ctx) throw new Error("This browser cannot draw images.");
  ctx.fillStyle = colors.background;
  ctx.fillRect(0, 0, width, height);
  ctx.fillStyle = colors.brand;
  ctx.fillRect(0, 0, width, 16);

  // `y` is the top of the next line; each line reserves its height before drawing
  // (canvas text is drawn from its baseline), then adds `after` below it.
  let y = padding;
  const text = (value: string, size: number, color: string, weight = 600, after = size * 0.5) => {
    y += size;
    ctx.font = `${weight} ${size}px ${font}`;
    ctx.fillStyle = color;
    ctx.fillText(value, padding, y, width - 2 * padding);
    y += after;
  };
  text(content.heading.toUpperCase(), 32, colors.muted, 700, 28);
  text(content.team, 52, colors.text, 700, 24);
  text(content.total, 120, colors.text, 900, 32);
  text(content.outcome, 42, colors.brand, 700, 56);

  const row = 36;
  const gap = 24;
  const panelTop = y - gap;
  ctx.fillStyle = colors.panel;
  ctx.fillRect(padding - 24, panelTop, width - 2 * padding + 48, content.phases.length * (row + gap) + gap * 2);
  y += gap;
  for (const line of content.phases) text(line, row, colors.text, 600, gap);
  y += gap * 3;

  for (const line of [content.batter, content.bowler]) if (line) text(line, 40, colors.text, 600, 28);
  if (content.pressure) {
    y += 16;
    text(content.pressure, 32, colors.muted, 600, 28);
  }
  if (content.turningPoint) {
    y += 16;
    text(content.turningPoint.line, 34, colors.muted, 600, 16);
    const change = content.turningPoint.change;
    const sign = change > 0 ? "+" : "−";
    text(`Win chance ${sign}${Math.abs(change).toFixed(1)} pp`, 48, change > 0 ? colors.up : colors.down, 800);
  }
  y = height - padding - 28;
  text(content.footer, 28, colors.muted, 600, 0);
  return canvas;
}

function toBlob(canvas: HTMLCanvasElement): Promise<Blob> {
  return new Promise((resolve, reject) =>
    canvas.toBlob((blob) => (blob ? resolve(blob) : reject(new Error("Could not make the image."))), "image/png"),
  );
}

export interface ShareDeps {
  makeCanvas: () => HTMLCanvasElement;
  navigator: Pick<Navigator, "share" | "canShare"> | undefined;
  download: (blob: Blob, name: string) => void;
}

export const browserDeps = (): ShareDeps => ({
  makeCanvas: () => document.createElement("canvas"),
  navigator: typeof navigator === "undefined" ? undefined : navigator,
  download: (blob, name) => {
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = name;
    a.click();
    setTimeout(() => URL.revokeObjectURL(url), 1_000);
  },
});

/** Shares the PNG where the device can share files, otherwise downloads it. */
export async function shareReport(report: InningsReport, deps: ShareDeps = browserDeps()): Promise<"shared" | "downloaded"> {
  const content = cardContent(report);
  const blob = await toBlob(drawCard(content, deps.makeCanvas()));
  const name = fileName(report);
  const file = new File([blob], name, { type: "image/png" });
  const nav = deps.navigator;
  if (nav?.share && nav.canShare?.({ files: [file] })) {
    await nav.share({ files: [file], title: `${content.team} ${content.total}`, text: content.outcome });
    return "shared";
  }
  deps.download(blob, name);
  return "downloaded";
}
