import { expect, test } from "@playwright/test";

import { matchId, replay, stepUntil } from "./helpers";

let id: string;
test.beforeAll(async () => {
  id = await matchId();
});
test.beforeEach(async () => {
  await replay(id, "reset");
});

test("US-B9: each alert type can be switched off; the pop-up follows the settings", async ({ page }) => {
  await page.goto(`/matches/${id}`);
  await expect(page.getByTestId("settings-button")).toBeVisible();
  const popup = page.getByTestId("shot-popup");

  // Default: every ball shows its field view clubbed inside the latest ball row, and vanishes from the previous row when the next ball arrives.
  await replay(id, "step");
  await expect(popup).toHaveCount(1);
  await expect(page.getByTestId("ball-row").first().getByTestId("shot-popup")).toHaveAttribute("data-seq", "1");

  await replay(id, "step");
  await expect(page.getByTestId("ball-row")).toHaveCount(2);
  await expect(popup).toHaveCount(1);
  await expect(page.getByTestId("ball-row").first().getByTestId("shot-popup")).toHaveAttribute("data-seq", "2");
  await expect(page.getByTestId("ball-row").nth(1).getByTestId("shot-popup")).toHaveCount(0);

  await page.getByTestId("settings-button").click();
  const sheet = page.getByRole("dialog", { name: "Settings" });
  await sheet.getByRole("radio", { name: "Alert balls" }).click();
  await sheet.getByRole("switch", { name: "Fours" }).click();
  await expect(sheet.getByRole("switch", { name: "Fours" })).toHaveAttribute("aria-checked", "false");
  await page.keyboard.press("Escape");

  // A plain ball and a four-only ball are now silent.
  const plain = await stepUntil(id, (b) => b.alerts.length === 0);
  await expect(page.getByTestId("ball-row").first()).toContainText(plain.label);
  await expect(popup).toHaveCount(0);
  const four = await stepUntil(id, (b) => b.alerts.length > 0 && b.alerts.every((a) => a.type === "four"));
  await expect(page.getByTestId("ball-row").first()).toContainText(four.label);
  await expect(popup).toHaveCount(0);

  // A wicket or six pops up once, with its badges.
  const big = await stepUntil(id, (b) => b.alerts.some((a) => a.type === "wicket" || a.type === "six"));
  await expect(popup).toHaveCount(1);
  await expect(popup).toHaveAttribute("data-seq", String(big.seq));
  const shown = big.alerts.filter((a) => a.type !== "four");
  await expect(page.getByTestId("shot-popup-badge")).toHaveCount(shown.length);

  // No duplicates: one pop-up per ball, and switching the mode off silences it.
  await page.getByTestId("settings-button").click();
  await sheet.getByRole("radio", { name: "Off" }).click();
  await page.keyboard.press("Escape");
  await expect(popup).toHaveCount(0);
  await stepUntil(id, (b) => b.alerts.length > 0);
  await expect(popup).toHaveCount(0);

  // Settings survive a reload.
  await page.reload();
  await page.getByTestId("settings-button").click();
  await expect(sheet.getByRole("radio", { name: "Off" })).toHaveAttribute("aria-checked", "true");
  await expect(sheet.getByRole("switch", { name: "Fours" })).toHaveAttribute("aria-checked", "false");
});

test("unfollowing the match silences the pop-up", async ({ page }) => {
  await page.goto(`/matches/${id}`);
  await page.getByTestId("settings-button").click();
  await page.getByRole("switch", { name: "Follow this match" }).click();
  await page.keyboard.press("Escape");
  const wicket = await stepUntil(id, (b) => b.alerts.some((a) => a.type === "wicket"));
  await expect(page.getByTestId("ball-row").first()).toContainText(wicket.label);
  await expect(page.getByTestId("shot-popup")).toHaveCount(0);
});
