import type { PressureBand } from "@/entities";

const BAND_TOKENS = 4; // --band-0 .. --band-3 in globals.css

/** Colour token for a Pressure Index band, by its position in the API's band list (Low first). */
export function bandColor(bands: PressureBand[], name: string): string {
  const index = bands.findIndex((b) => b.name === name);
  const slot = Math.min(Math.max(index, 0), BAND_TOKENS - 1);
  return `var(--band-${slot})`;
}

/** Band name whose inclusive `[min, max]` range contains `value`. */
export function bandForValue(value: number, bands: PressureBand[], fallback: string): string {
  return bands.find((b) => value >= b.min && value <= b.max)?.name ?? fallback;
}

/**
 * Pressure reading from the selected team's perspective.
 * The underlying PI measures pressure on the batting side (`0..100`);
 * the bowling side experiences the complement (`100 - PI`).
 */
export function pressureForTeam(
  pi: number,
  band: string,
  bands: PressureBand[],
  battingTeamId: string,
  selectedTeamId: string | null,
): { value: number; band: string; isBowling: boolean } {
  if (!selectedTeamId || selectedTeamId === battingTeamId) {
    return { value: pi, band, isBowling: false };
  }
  const value = Math.min(100, Math.max(0, 100 - pi));
  return { value, band: bandForValue(value, bands, band), isBowling: true };
}
