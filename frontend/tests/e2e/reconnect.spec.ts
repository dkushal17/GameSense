import { type WebSocketRoute, expect, test } from "@playwright/test";

import { balls, getJson, matchId, replay, steps } from "./helpers";

let id: string;
test.beforeAll(async () => {
  id = await matchId();
});
test.beforeEach(async () => {
  await replay(id, "reset");
  await steps(id, 4);
});

async function expectState(page: import("@playwright/test").Page) {
  const feed = await balls(id);
  await expect(page.getByTestId("ball-row")).toHaveCount(feed.balls.length);
  const detail = await getJson<{ header: { runs: number; wickets: number } }>(`/matches/${id}`);
  await expect(page.getByTestId("score")).toHaveText(`${detail.header.runs}/${detail.header.wickets}`);
}

test("US-B10: missed balls are fetched over REST after a gap", async ({ page }) => {
  let drop = false;
  await page.routeWebSocket(/\/ws\/matches\//, (ws) => {
    const server = ws.connectToServer();
    server.onMessage((message) => {
      const type = JSON.parse(String(message)).type as string;
      if (drop && (type === "ball" || type === "pressure")) return; // lost on the way
      ws.send(message);
    });
  });
  await page.goto(`/matches/${id}`);
  await expect(page.getByTestId("ball-row")).toHaveCount(4);

  drop = true;
  await steps(id, 3); // these three never reach the page
  await expect(page.getByTestId("ball-row")).toHaveCount(4);
  drop = false;
  const resync = page.waitForRequest((r) => r.url().includes(`/matches/${id}/balls?since_seq=`));
  await replay(id, "step"); // seq 8 arrives: a gap after seq 4
  await resync;
  await expectState(page);
  const labels = await page.getByTestId("ball-row").evaluateAll((els) => els.map((e) => e.querySelector("span.tabular")?.textContent));
  // Every ball once, in order: nothing missing and nothing doubled.
  expect(labels).toEqual((await balls(id)).balls.map((b) => b.label).reverse());
});

test("US-B10: after the connection drops, the app reconnects and shows the correct state", async ({ page }) => {
  const sockets: WebSocketRoute[] = [];
  await page.routeWebSocket(/\/ws\/matches\//, (ws) => {
    sockets.push(ws);
    ws.connectToServer();
  });
  await page.goto(`/matches/${id}`);
  await expect(page.getByTestId("ball-row")).toHaveCount(4);

  await sockets[0].close({ code: 4000, reason: "network lost" });
  await steps(id, 5); // bowled while offline
  await expect.poll(() => sockets.length, { timeout: 15_000 }).toBeGreaterThan(1);
  await expectState(page);

  await replay(id, "step"); // and it is live again
  await expectState(page);
});
