import { expect, test } from "@playwright/test";

import { getJson, matchId, officialTotals, replay, steps } from "./helpers";

interface PressureApi {
  innings: { innings_no: number; points: { pi: number; wicket: boolean }[] }[];
}

let id: string;
test.beforeAll(async () => {
  id = await matchId();
});
test.beforeEach(async () => {
  await replay(id, "reset");
});

test("US-B4: the scorecard totals equal the official scorecard", async ({ page }) => {
  await replay(id, "finish");
  await page.goto(`/matches/${id}/scorecard`);
  const official = officialTotals();
  const tabs = page.locator("main").getByRole("tab");
  await expect(tabs).toHaveCount(official.length);
  for (const [i, inn] of official.entries()) {
    await tabs.nth(i).click();
    await expect(page.getByTestId("total")).toContainText(`${inn.runs}/${inn.wickets}`);
  }
  await expect(page.getByTestId("batting-row").first()).toBeVisible();
  await expect(page.getByTestId("bowling-row").first()).toBeVisible();
});

test("US-B7: the header gauge follows the Pressure Index within 1 s of each ball", async ({ page }) => {
  await steps(id, 6);
  await page.goto(`/matches/${id}`);
  await expect(page.getByTestId("pressure-meter")).toBeVisible();
  for (let i = 0; i < 4; i++) {
    await replay(id, "step");
    const pressure = await getJson<PressureApi>(`/matches/${id}/pressure`);
    const innings = pressure.innings.filter((p) => p.points.length).at(-1)!;
    await expect(page.getByTestId("pressure-value")).toHaveText(String(innings.points.at(-1)!.pi), { timeout: 1_000 });
  }
});

test("US-B8 and Charts: Manhattan, worm, run rate and the Pressure breakdown and chart", async ({ page }) => {
  await replay(id, "finish");
  await page.goto(`/matches/${id}/charts`);
  for (const title of ["Manhattan · runs per over", "Worm · cumulative runs", "Run rate"]) {
    await expect(page.getByText(title)).toBeVisible();
  }
  await expect(page.getByTestId("charts").locator("svg.recharts-surface").first()).toBeVisible();

  const panel = page.getByTestId("pressure-panel");
  await expect(panel.getByTestId("pressure-component")).toHaveCount(4);
  const pressure = await getJson<PressureApi>(`/matches/${id}/pressure`);
  const scorecard = await getJson<{ innings: { wickets: number }[] }>(`/matches/${id}/scorecard`);
  const tabs = panel.getByRole("tab");
  for (const [i, inn] of pressure.innings.entries()) {
    await tabs.nth(i).click();
    const chart = panel.getByTestId("pressure-chart");
    // Every legal ball is a point; every wicket is marked.
    await expect(chart).toHaveAttribute("data-points", String(inn.points.length));
    await expect(chart).toHaveAttribute("data-wickets", String(scorecard.innings[i].wickets));
    await expect(chart.getByTestId("pressure-wicket")).toHaveCount(inn.points.filter((p) => p.wicket).length);
  }
});

test("Info: start date, both playing XIs and impact players, no result", async ({ page }) => {
  await steps(id, 3);
  await page.goto(`/matches/${id}/info`);
  await expect(page.getByTestId("start-time")).toBeVisible();
  await expect(page.getByTestId("squad")).toHaveCount(2);
  await expect(page.getByTestId("impact-player")).toHaveCount(2);
  await expect(page.locator("main")).not.toContainText("won by");
});

test("Venue: overview and pitch report render cleanly without hypothetical labels or source attributions", async ({ page }) => {
  await page.goto(`/matches/${id}/venue`);
  const overview = page.getByTestId("venue-overview");
  await expect(overview).toBeVisible();
  await expect(overview).not.toContainText(/hypothetical|Not reported|Wikipedia|Cricsheet|ESPNcricinfo|NDTV|Cricbuzz|Wikimedia/i);
  await expect(page.getByTestId("venue-sources")).toHaveCount(0);
  const report = page.getByRole("region", { name: "Match pitch report" });
  await expect(report).toBeVisible();
  await expect(report).toContainText("Mixed red and black soil");
  await expect(report).toContainText("Light, sparse grass (rolled flat)");
  await expect(report).toContainText("Low surface moisture, dry underneath");
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth > window.innerWidth);
  expect(overflow).toBe(false);
});

test("Pressure toggle switches between GT and RCB across header and Charts tab", async ({ page }) => {
  await steps(id, 6);
  await page.goto(`/matches/${id}`);
  await expect(page.getByTestId("pressure-meter")).toBeVisible();

  const headerToggle = page.getByRole("region", { name: "Match scoreboard" }).getByTestId("pressure-team-toggle");
  await expect(headerToggle).toBeVisible();
  const initialLabel = (await headerToggle.textContent()) ?? "";
  const batPi = Number(await page.getByTestId("pressure-value").textContent());
  const bowlPi = 100 - batPi;

  await headerToggle.click();
  await expect(page.getByTestId("pressure-value")).toHaveText(String(bowlPi));
  const flippedLabel = (await headerToggle.textContent()) ?? "";
  expect(flippedLabel).not.toBe(initialLabel);

  await page.getByRole("link", { name: "Charts" }).click();
  const panel = page.getByTestId("pressure-panel");
  await expect(panel).toBeVisible();
  await expect(panel.getByTestId("pressure-now")).toContainText(String(bowlPi));
  const panelToggle = panel.getByTestId("pressure-team-toggle");
  await expect(panelToggle).toHaveText(flippedLabel);

  await panelToggle.click();
  await expect(panel.getByTestId("pressure-now")).toContainText(String(batPi));
  await expect(page.getByTestId("pressure-value")).toHaveText(String(batPi));
});

test("PA.11 Dew Impact: main-screen scenario guide and Venue replay sync without future leakage", async ({ page }) => {
  await steps(id, 6);
  await page.goto(`/matches/${id}`);

  // Header scoreboard places batter/bowler crease card and Dew Low/Medium/High guide above tabs.
  const scoreboard = page.getByRole("region", { name: "Match scoreboard" });
  await expect(scoreboard.getByTestId("batter").first()).toBeVisible();
  await expect(scoreboard.getByTestId("bowler-figures")).toBeVisible();
  const liveCard = scoreboard.getByTestId("dew-live-card");
  await expect(liveCard).toBeVisible();
  await expect(liveCard.getByTestId("dew-level-tab-low")).toBeVisible();
  await expect(liveCard.getByTestId("dew-level-tab-medium")).toBeVisible();
  await expect(liveCard.getByTestId("dew-level-tab-high")).toBeVisible();
  await liveCard.getByTestId("dew-level-tab-high").click();
  await expect(liveCard.getByTestId("dew-scenario-body")).toContainText("slick ball favours batters");

  // Clicking Full analysis navigates straight to the full Dew Impact section on Venue tab.
  await liveCard.getByTestId("dew-full-analysis-btn").click();
  await expect(page).toHaveURL(new RegExp(`/matches/${id}/venue#dew-impact$`));
  const section = page.getByTestId("dew-impact-section");
  await expect(section).toBeVisible();
  await expect(section.getByTestId("dew-risk-category")).toHaveText("Low");
  await expect(section.getByTestId("dew-timeline-step")).toHaveCount(1);
  await expect(section.getByTestId("dew-observations-status")).toHaveText("On-field dew not confirmed.");
  await expect(section.getByTestId("dew-tactical-card")).toHaveCount(7);
  await expect(section.getByTestId("dew-attribution")).toContainText("Open-Meteo Historical Weather API");
  await expect(section.getByTestId("dew-attribution")).toContainText("not direct measurements inside the stadium");

  // Finish replay -> 2nd innings reaches 23:00 IST Moderate risk and all 5 evening hours.
  await replay(id, "finish");
  await page.reload();
  await expect(section.getByTestId("dew-risk-category")).toHaveText("Moderate");
  await expect(section.getByTestId("dew-timeline-step")).toHaveCount(5);
  await expect(section.getByTestId("dew-innings-1")).toContainText("Peak Low (1/5)");
  await expect(section.getByTestId("dew-innings-2")).toContainText("Peak Moderate (3/5)");
});
