import { expect, test } from "@playwright/test";

import { getJson, matchId, replay, steps } from "./helpers";

interface FieldApi {
  placed_balls: number;
  batters: { id: string; name: string; left_handed: boolean }[];
  bowlers: { id: string; name: string }[];
  balls: { seq: number; placed: boolean; runs: number; outcome: string }[];
  zone_totals: { zone: number; runs: number }[];
}

let id: string;
test.beforeAll(async () => {
  id = await matchId();
});
test.beforeEach(async () => {
  await replay(id, "reset");
  await replay(id, "finish");
});

const fv = (q: string) => getJson<FieldApi>(`/matches/${id}/fieldview?innings=1${q}`);

test("US-B5: filtered to a batter, every scoring shot with placement is drawn", async ({ page }) => {
  await page.goto(`/matches/${id}/field`);
  await page.getByRole("tab", { name: "1st innings" }).click();
  const all = await fv("");
  const batter = all.batters.find((b) => b.left_handed) ?? all.batters[0];
  await page.getByLabel("Batter").selectOption(batter.id);
  const mine = await fv(`&batter=${batter.id}`);
  const shots = page.locator("main").getByTestId("shot");
  await expect(shots).toHaveCount(mine.placed_balls);
  const scoring = mine.balls.filter((b) => b.placed && b.runs > 0).map((b) => String(b.seq));
  const drawn = await shots.evaluateAll((els) => els.map((e) => e.getAttribute("data-seq")));
  expect(drawn).toEqual(expect.arrayContaining(scoring));
  // A left-hander's field is mirrored: the off side swaps.
  await expect(page.getByText(batter.left_handed ? "OFF" : "LEG", { exact: true })).toHaveCount(1);
});

test("US-B6: filtered to a bowler, runs conceded per zone; tapping a zone lists its balls", async ({ page }) => {
  await page.goto(`/matches/${id}/field`);
  await page.getByRole("tab", { name: "1st innings" }).click();
  const bowler = (await fv("")).bowlers[0];
  await page.getByLabel("Bowler").selectOption(bowler.id);
  const data = await fv(`&bowler=${bowler.id}`);
  await expect(page.locator("main").getByTestId("shot")).toHaveCount(data.placed_balls);
  const busiest = [...data.zone_totals].sort((a, b) => b.runs - a.runs)[0];
  await page.locator(`[data-testid="zone"][data-zone="${busiest.zone}"]`).dispatchEvent("click");
  await expect(page.getByTestId("zone-card")).toContainText(`${busiest.runs} run`);
  await expect(page.getByTestId("ball-list").first()).toBeVisible();

  await page.getByLabel("Outcome").selectOption("boundaries");
  await expect.poll(async () =>
    (await page.locator("main").getByTestId("shot").evaluateAll((els) => els.map((e) => e.getAttribute("data-outcome")))).every(
      (o) => o === "four" || o === "six",
    ),
  ).toBe(true);
});

test("a ball opened from the feed is highlighted on the field", async ({ page }) => {
  await replay(id, "reset");
  await steps(id, 15);
  await page.goto(`/matches/${id}`);
  const link = page.getByTestId("field-link").first();
  const href = await link.getAttribute("href");
  const seq = href!.split("ball=")[1];
  await link.click();
  await expect(page).toHaveURL(/\/field\?ball=\d+/);
  await expect(page.locator(`main [data-testid="shot"][data-seq="${seq}"]`)).toHaveAttribute("opacity", "1");
});

test("Field tab displays boundary dimensions", async ({ page }) => {
  await page.goto(`/matches/${id}/field`);
  await expect(page.getByTestId("boundary-dimensions")).toContainText("75 m straight");
  await expect(page.getByTestId("boundary-dimensions")).toContainText("71 m off");
  await expect(page.getByTestId("boundary-dimensions-svg")).toContainText("75m straight");
});
