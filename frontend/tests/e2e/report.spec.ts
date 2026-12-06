import { readFileSync } from "node:fs";

import { expect, test } from "@playwright/test";

import { expectNoOverflow, getJson, matchId, officialTotals, replay } from "./helpers";

let id: string;
test.beforeAll(async () => {
  id = await matchId();
});
test.beforeEach(async () => {
  await replay(id, "reset");
});

test("A4: the Report tab waits for the innings, then shows and shares the report", async ({ page }) => {
  await page.goto(`/matches/${id}/report`);
  await expect(page.getByText("The report is ready when the innings ends")).toBeVisible();

  await replay(id, "finish"); // the page follows the replay by itself
  const report = page.getByTestId("innings-report");
  await expect(report).toHaveAttribute("data-innings", "2");
  const [first, second] = officialTotals();
  await expect(page.getByTestId("report-summary")).toContainText(`${second.runs}/${second.wickets}`);
  await expect(page.getByTestId("report-outcome")).toHaveText("Royal Challengers Bengaluru won by 5 wickets");
  await expect(page.getByTestId("report-phase")).toHaveCount(3);
  await expect(page.getByTestId("turning-point")).toHaveCount(5);
  await expect(page.getByTestId("report-coming-later")).toBeVisible();
  await expectNoOverflow(page);

  // Phase runs add up to the innings total.
  const phaseRuns = await page.getByTestId("report-phase").evaluateAll((rows) =>
    rows.map((r) => Number(r.querySelectorAll("td")[1]?.textContent ?? 0)),
  );
  expect(phaseRuns.reduce((a, b) => a + b, 0)).toBe(second.runs);

  // The 1st innings report.
  await page.getByRole("tab", { name: /1st innings/ }).click();
  await expect(report).toHaveAttribute("data-innings", "1");
  await expect(page.getByTestId("report-outcome")).toHaveText(`Target ${first.runs + 1}`);

  // A top performer opens the Player Card; a turning point opens the Field View.
  await page.getByTestId("report-batters").getByTestId("player-name").first().click();
  await expect(page.getByRole("dialog")).toBeVisible();
  await page.keyboard.press("Escape");
  const api = await getJson<{ turning_points: { seq: number; placed: boolean }[] }>(`/matches/${id}/report?innings=1`);
  const placed = api.turning_points.find((t) => t.placed)!;
  expect(placed).toBeDefined(); // the commentary file places these balls
  await page.locator(`[data-testid="turning-point"][data-seq="${placed.seq}"]`).getByTestId("turning-field-link").click();
  await expect(page).toHaveURL((url) => url.pathname.endsWith("/field") && url.search === `?ball=${placed.seq}`);
  await page.goBack();

  // Back on the tab it opens on the latest report again.
  await expect(report).toHaveAttribute("data-innings", "2");

  // Share: desktop Chromium cannot share files, so the PNG downloads.
  const download = page.waitForEvent("download");
  await page.getByTestId("report-share").click();
  const file = await download;
  expect(file.suggestedFilename()).toBe("innings-2-rcb-report.png");
  const png = readFileSync((await file.path())!);
  expect(png.subarray(1, 4).toString()).toBe("PNG");
  expect([png.readUInt32BE(16), png.readUInt32BE(20)]).toEqual([1080, 1350]);
  await expect(page.getByRole("status").filter({ hasText: "Image saved" })).toBeVisible();
});
