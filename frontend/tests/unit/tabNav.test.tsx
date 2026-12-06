import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { TabNav } from "@/shared/ui/TabNav";

let path = "/m/venue";
vi.mock("next/navigation", () => ({ usePathname: () => path }));
afterEach(cleanup);

const ITEMS = ["live", "field", "scorecard", "charts", "report", "venue", "info"].map((t) => ({ href: `/m/${t}`, label: t }));

// jsdom has no layout: each tab is 60 px wide, the strip shows 200 px.
function fakeLayout() {
  vi.spyOn(HTMLElement.prototype, "offsetLeft", "get").mockImplementation(function (this: HTMLElement) {
    const i = ITEMS.findIndex((t) => this.getAttribute("href") === t.href);
    return i < 0 ? 0 : i * 60;
  });
  vi.spyOn(HTMLElement.prototype, "offsetWidth", "get").mockReturnValue(60);
  vi.spyOn(HTMLElement.prototype, "clientWidth", "get").mockReturnValue(200);
}

describe("TabNav", () => {
  it("marks the active tab and scrolls it into view", () => {
    fakeLayout();
    render(<TabNav items={ITEMS} />);
    expect(screen.getByRole("link", { name: "venue" }).getAttribute("aria-current")).toBe("page");
    expect(screen.getByRole("navigation").scrollLeft).toBe(5 * 60 + 60 - 200);
  });

  it("scrolls back for a tab left of the view", () => {
    fakeLayout();
    path = "/m/venue";
    const { rerender } = render(<TabNav items={ITEMS} />);
    path = "/m/field";
    rerender(<TabNav items={ITEMS} />);
    expect(screen.getByRole("navigation").scrollLeft).toBe(60);
    vi.restoreAllMocks();
  });
});
