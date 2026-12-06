import { describe, expect, it, vi } from "vitest";

import { ApiError, createRestClient } from "@/shared/api/rest";

function respond(status: number, body: unknown) {
  return vi.fn(async () => new Response(JSON.stringify(body), { status, statusText: status === 200 ? "OK" : "Not Found" }));
}

describe("rest client", () => {
  it("builds URLs and parses JSON", async () => {
    const fetcher = respond(200, { ok: true });
    const client = createRestClient("http://api", fetcher);
    await client.getMatches();
    await client.getMatch("m 1");
    await client.getScorecard("m1");
    await client.getCharts("m1");
    await client.getBalls("m1", 7);
    await client.getReplay("m1");
    const result = await client.sendReplay("m1", { action: "step" });
    expect(result).toEqual({ ok: true });
    const urls = fetcher.mock.calls.map((call) => (call as unknown[])[0]);
    expect(urls).toEqual([
      "http://api/api/v1/matches",
      "http://api/api/v1/matches/m%201",
      "http://api/api/v1/matches/m1/scorecard",
      "http://api/api/v1/matches/m1/charts",
      "http://api/api/v1/matches/m1/balls?since_seq=7",
      "http://api/api/v1/matches/m1/replay",
      "http://api/api/v1/matches/m1/replay",
    ]);
    const init = (fetcher.mock.calls[6] as unknown[])[1] as RequestInit;
    expect(init.method).toBe("POST");
    expect(init.body).toBe(JSON.stringify({ action: "step" }));
  });

  it("raises ApiError with the server detail", async () => {
    const client = createRestClient("http://api", respond(404, { detail: "match not found" }));
    await expect(client.getMatch("x")).rejects.toMatchObject({ status: 404, message: "match not found" });
  });

  it("falls back to the status text for non-JSON errors", async () => {
    const fetcher = vi.fn(async () => new Response("boom", { status: 500, statusText: "Server Error" }));
    await expect(createRestClient("http://api", fetcher).getMatches()).rejects.toMatchObject({
      status: 500,
      message: "Server Error",
    });
  });

  it("explains when the server is unreachable", async () => {
    const fetcher = vi.fn(async () => {
      throw new TypeError("fetch failed");
    });
    const error = await createRestClient("http://api", fetcher).getMatches().catch((e: unknown) => e);
    expect(error).toBeInstanceOf(ApiError);
    expect((error as ApiError).status).toBe(0);
  });
});
