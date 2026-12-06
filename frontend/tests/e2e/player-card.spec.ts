import { expect, test } from "@playwright/test";

import { expectNoOverflow, getJson, matchId, replay, steps } from "./helpers";

let id: string;
test.beforeAll(async () => {
  id = await matchId();
});
test.beforeEach(async () => {
  await replay(id, "reset");
  await steps(id, 12);
});

test("Player Card opens from the Scorecard with this match's figures", async ({ page }) => {
  await page.goto(`/matches/${id}/scorecard`);
  const row = page.getByTestId("batting-row").first();
  const name = (await row.getByTestId("player-name").textContent())!.trim();
  await row.getByTestId("player-name").click();
  const card = page.getByRole("dialog");
  await expect(card).toBeVisible();
  const scorecard = await getJson<{ innings: { batting: { id: string; name: string; runs: number; balls: number }[] }[] }>(
    `/matches/${id}/scorecard`,
  );
  const line = scorecard.innings[0].batting.find((b) => b.name === name)!;
  await expect(card.getByTestId("match-batting")).toContainText(`(${line.balls})`);
  await expect(card.getByTestId("history-count")).toContainText("earlier matches in our data");
  await expectNoOverflow(page);
  await page.keyboard.press("Escape");
  await expect(card).toBeHidden();
});

test("Player Card opens from the ball feed for the bowler and the batter", async ({ page }) => {
  await page.goto(`/matches/${id}`);
  const names = page.getByTestId("ball-row").first().getByTestId("ball-players").getByTestId("player-name");
  await names.nth(0).click();
  await expect(page.getByRole("dialog").getByTestId("match-bowling")).toBeVisible();
  await page.getByRole("button", { name: "Close player card" }).click();
  await names.nth(1).click();
  await expect(page.getByRole("dialog").getByTestId("match-batting")).toBeVisible();
  await page.getByTestId("player-card-backdrop").click({ position: { x: 5, y: 5 } });
  await expect(page.getByRole("dialog")).toBeHidden();
});
