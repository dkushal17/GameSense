import { readFileSync } from "node:fs";
import path from "node:path";

import { type Page, expect } from "@playwright/test";

/** The real backend the Playwright config starts (single-match simulation, `1535465.json`). */
export const API = "http://localhost:8000/api/v1";

export async function getJson<T = Record<string, unknown>>(url: string): Promise<T> {
  const response = await fetch(`${API}${url}`);
  expect(response.ok, `${url} -> ${response.status}`).toBe(true);
  return (await response.json()) as T;
}

export async function matchId(): Promise<string> {
  const matches = await getJson<{ id: string }[]>("/matches");
  return matches[0].id;
}

/** Drives the replay over REST, as an operator would; the page must update by itself. */
export async function replay(id: string, action: "reset" | "step" | "finish" | "pause"): Promise<void> {
  const response = await fetch(`${API}/matches/${id}/replay`, {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify({ action }),
  });
  expect(response.ok, `replay ${action} -> ${response.status}`).toBe(true);
}

export async function steps(id: string, n: number): Promise<void> {
  for (let i = 0; i < n; i++) await replay(id, "step");
}

export interface ApiBall {
  seq: number;
  label: string;
  innings_no: number;
  alerts: { type: string; title: string; text: string }[];
}

export async function balls(id: string): Promise<{ last_seq: number; balls: ApiBall[] }> {
  return getJson(`/matches/${id}/balls`);
}

/** Steps until the newest ball matches `pred`, and returns it. */
export async function stepUntil(id: string, pred: (b: ApiBall) => boolean, max = 120): Promise<ApiBall> {
  for (let i = 0; i < max; i++) {
    await replay(id, "step");
    const newest = (await balls(id)).balls.at(-1);
    if (newest && pred(newest)) return newest;
  }
  throw new Error("no such ball in the replay");
}

/** Official totals straight from the Cricsheet file the replay plays. */
export function officialTotals(): { runs: number; wickets: number }[] {
  const file = path.resolve(__dirname, "../../../backend/tests/fixtures/cricsheet/1535465.json");
  const data = JSON.parse(readFileSync(file, "utf-8")) as {
    innings: { overs: { deliveries: { runs: { total: number }; wickets?: unknown[] }[] }[] }[];
  };
  return data.innings.map((inn) => {
    const ds = inn.overs.flatMap((o) => o.deliveries);
    return { runs: ds.reduce((t, d) => t + d.runs.total, 0), wickets: ds.reduce((t, d) => t + (d.wickets?.length ?? 0), 0) };
  });
}

/** Marks the document so a reload (which drops the mark) is caught. */
export async function markNoReload(page: Page): Promise<() => Promise<void>> {
  await page.evaluate(() => ((window as unknown as { __e2e: boolean }).__e2e = true));
  return async () => {
    expect(await page.evaluate(() => (window as unknown as { __e2e?: boolean }).__e2e)).toBe(true);
  };
}

/** No horizontal scroll at the current viewport. */
export async function expectNoOverflow(page: Page): Promise<void> {
  const over = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
  expect(over).toBeLessThanOrEqual(0);
}
