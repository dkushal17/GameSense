export type ChipTone = "dot" | "run" | "four" | "six" | "wicket" | "extra";

/** Visual tone of a "This over" chip such as `•`, `1`, `4`, `6`, `W`, `wd`, `2nb`, `1lb`. */
export function chipTone(chip: string): ChipTone {
  if (chip === "W") return "wicket";
  if (chip === "•") return "dot";
  if (/(wd|nb|lb|b)$/.test(chip)) return "extra";
  if (chip === "4") return "four";
  if (chip === "6") return "six";
  return "run";
}

export function plural(n: number, word: string, pluralWord = `${word}s`): string {
  return `${n} ${n === 1 ? word : pluralWord}`;
}

/** Score as `155/8`, or `155` when all out is not relevant. */
export function scoreText(runs: number, wickets: number): string {
  return wickets === 10 ? `${runs}` : `${runs}/${wickets}`;
}

/** Date (and time when known) in the viewer's time zone. */
export function formatStart(
  iso: string,
  timeKnown: boolean,
  locale?: string,
  timeZone?: string,
): string {
  const date = new Date(iso);
  const options: Intl.DateTimeFormatOptions = timeKnown
    ? { dateStyle: "medium", timeStyle: "short", timeZone }
    : { dateStyle: "medium", timeZone };
  return new Intl.DateTimeFormat(locale, options).format(date);
}

/** Percentage of `part` in `total`, safe for zero totals. */
export function share(part: number, total: number): number {
  return total <= 0 ? 0 : (part / total) * 100;
}

/** Stable hue (0-359) for a team id, so each team keeps one accent colour. */
export function teamHue(id: string): number {
  let hash = 0;
  for (const ch of id) hash = (hash * 31 + ch.charCodeAt(0)) % 360;
  return hash;
}
