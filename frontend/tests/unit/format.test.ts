import { describe, expect, it } from "vitest";

import { cn } from "@/shared/lib/cn";
import { wsUrl } from "@/shared/lib/config";
import { chipTone, formatStart, plural, scoreText, share } from "@/shared/lib/format";

describe("format helpers", () => {
  it.each([
    ["•", "dot"],
    ["1", "run"],
    ["3", "run"],
    ["4", "four"],
    ["6", "six"],
    ["W", "wicket"],
    ["wd", "extra"],
    ["5wd", "extra"],
    ["nb", "extra"],
    ["2nb", "extra"],
    ["1lb", "extra"],
    ["4b", "extra"],
    ["5", "run"],
  ])("chip %s is %s", (chip, tone) => {
    expect(chipTone(chip)).toBe(tone);
  });

  it("pluralises", () => {
    expect(plural(1, "run")).toBe("1 run");
    expect(plural(2, "run")).toBe("2 runs");
    expect(plural(0, "ball")).toBe("0 balls");
    expect(plural(2, "match", "matches")).toBe("2 matches");
  });

  it("formats scores", () => {
    expect(scoreText(155, 8)).toBe("155/8");
    expect(scoreText(96, 10)).toBe("96");
  });

  it("formats start times in the viewer's zone", () => {
    const iso = "2026-05-31T12:00:00+00:00";
    expect(formatStart(iso, false, "en-GB", "Asia/Kolkata")).toBe("31 May 2026");
    expect(formatStart(iso, true, "en-GB", "Asia/Kolkata")).toBe("31 May 2026, 17:30");
    expect(formatStart(iso, true, "en-GB", "America/New_York")).toBe("31 May 2026, 08:00");
  });

  it("computes shares safely", () => {
    expect(share(1, 4)).toBe(25);
    expect(share(3, 0)).toBe(0);
  });

  it("joins class names", () => {
    expect(cn("a", false, null, undefined, "b")).toBe("a b");
  });

  it("derives the websocket url", () => {
    expect(wsUrl("/ws/x", "http://localhost:8000")).toBe("ws://localhost:8000/ws/x");
    expect(wsUrl("/ws/x", "https://api.example")).toBe("wss://api.example/ws/x");
  });
});
