import { expect, test } from "@playwright/test";

import { balls, expectNoOverflow, getJson, markNoReload, matchId, replay, steps } from "./helpers";

let id: string;
test.beforeAll(async () => {
  id = await matchId();
});
test.beforeEach(async () => {
  await replay(id, "reset");
});

test("US-B1: Home lists the match within 2 s and opens it", async ({ page }) => {
  const started = Date.now();
  await page.goto("/");
  const link = page.locator(`a[href="/matches/${id}"]`).first();
  await expect(link).toBeVisible({ timeout: 2_000 });
  expect(Date.now() - started).toBeLessThan(2_000 + 1_500); // page load + list
  await expectNoOverflow(page);
  await link.click();
  await expect(page).toHaveURL(new RegExp(`/matches/${id}$`));
  await expect(page.getByRole("heading", { name: "No balls bowled yet" }).or(page.getByText("No balls bowled yet"))).toBeVisible();
});

test("US-B2: the header and feed update without a reload", async ({ page }) => {
  await page.goto(`/matches/${id}`);
  await expect(page.getByText("No balls bowled yet")).toBeVisible();
  const noReload = await markNoReload(page);
  for (let i = 1; i <= 3; i++) {
    const sent = Date.now();
    await replay(id, "step");
    await expect(page.getByTestId("ball-row")).toHaveCount(i, { timeout: 5_000 });
    expect(Date.now() - sent).toBeLessThan(5_000);
  }
  const detail = await getJson<{ header: { runs: number; wickets: number } }>(`/matches/${id}`);
  await expect(page.getByTestId("score")).toHaveText(`${detail.header.runs}/${detail.header.wickets}`);
  // The replay bar plays it too.
  await page.getByRole("button", { name: "Next ball" }).click();
  await expect(page.getByTestId("ball-row")).toHaveCount(4);
  await expect(page.getByTestId("replay-position")).toContainText("4");
  await noReload();
});

test("US-B3: every ball is in the feed, in order, with end-of-over rows", async ({ page }) => {
  await steps(id, 20);
  await page.goto(`/matches/${id}`);
  const feed = await balls(id);
  const rows = page.getByTestId("ball-row");
  await expect(rows).toHaveCount(feed.balls.length);
  // Newest first.
  const shown = await rows.evaluateAll((els) => els.map((e) => e.querySelector("span.tabular")?.textContent?.trim()));
  expect(shown).toEqual(feed.balls.map((b) => b.label).reverse());
  // One end-of-over row per completed over (20 deliveries include wides: at least 2 overs).
  const overs = await page.getByTestId("over-row").count();
  const completed = new Set(feed.balls.map((b) => b.label.split(".")[0])).size - 1;
  expect(overs).toBeGreaterThanOrEqual(completed);
  await expect(page.getByTestId("over-row").first()).toContainText("End of over");
  // Filters.
  await page.getByRole("button", { name: "Boundaries" }).click();
  const highlights = await page.getByTestId("ball-row").evaluateAll((els) => els.map((e) => e.getAttribute("data-highlight")));
  expect(highlights.every((h) => h === "four" || h === "six")).toBe(true);
});

test("360 px: the match page and its tabs fit the phone screen", async ({ page }) => {
  await steps(id, 30);
  for (const tab of ["", "/field", "/scorecard", "/charts", "/info"]) {
    await page.goto(`/matches/${id}${tab}`);
    await page.waitForLoadState("networkidle");
    await expectNoOverflow(page);
  }
});
