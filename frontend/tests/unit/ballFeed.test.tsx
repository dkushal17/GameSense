import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";

import { BallFeedView, buildFeedRows } from "@/features/ball-feed";
import { usePlayerCard } from "@/stores/playerCardStore";

import { ball } from "./fixtures";

afterEach(cleanup);

const overEnd = { over: 1, runs: 11, wickets: 1, score: "11/1", batters: "A 5 (3) · B 2 (2)", bowler: "C 1.0-0-11-1" };

const balls = [
  ball(1, { chip: "1", runs: 1 }),
  ball(2, { chip: "4", runs: 4, is_four: true, text: "X to Y, FOUR" }),
  ball(3, { chip: "W", runs: 0, is_wicket: true, text: "X to Y, no run. OUT! Y b X" }),
  ball(4, { chip: "6", runs: 6, is_six: true, end_of_over: overEnd }),
  ball(5, { innings_no: 2, chip: "•", runs: 0, label: "0.1" }),
];

describe("buildFeedRows", () => {
  it("orders newest first with over summaries above their over and innings headers", () => {
    const rows = buildFeedRows(balls);
    expect(rows.map((r) => (r.kind === "ball" ? r.ball.seq : r.kind))).toEqual([
      5,
      "innings",
      "over",
      4,
      3,
      2,
      1,
      "innings",
    ]);
  });

  it("filters to boundaries or wickets and drops over rows", () => {
    const seqs = (f: "boundaries" | "wickets") =>
      buildFeedRows(balls, f).flatMap((r) => (r.kind === "ball" ? [r.ball.seq] : []));
    expect(seqs("boundaries")).toEqual([4, 2]);
    expect(seqs("wickets")).toEqual([3]);
    expect(buildFeedRows(balls, "wickets").some((r) => r.kind === "over")).toBe(false);
  });
});

describe("BallFeedView", () => {
  it("renders deliveries newest first", () => {
    render(<BallFeedView balls={balls} latestSeq={5} />);
    const rows = screen.getAllByTestId("ball-row");
    expect(rows.map((r) => r.textContent?.match(/^0\.\d/)?.[0])).toEqual(["0.1", "0.4", "0.3", "0.2", "0.1"]);
  });

  it("inserts the end-of-over summary", () => {
    render(<BallFeedView balls={balls} />);
    const over = screen.getByTestId("over-row");
    expect(over.textContent).toContain("End of over 1");
    expect(over.textContent).toContain("11 runs · 1 wkt");
    expect(over.textContent).toContain("C 1.0-0-11-1");
    expect(screen.getAllByTestId("innings-row").map((r) => r.textContent)).toEqual([
      "2nd innings",
      "1st innings",
    ]);
  });

  it("highlights boundaries and wickets with badges", () => {
    render(<BallFeedView balls={balls} />);
    const highlighted = screen
      .getAllByTestId("ball-row")
      .map((r) => r.getAttribute("data-highlight"))
      .filter(Boolean);
    expect(highlighted).toEqual(["six", "wicket", "four"]);
    expect(screen.getAllByTestId("badge").map((b) => b.textContent)).toEqual(["six", "Wicket", "four"]);
  });

  it("switches filters", () => {
    render(<BallFeedView balls={balls} />);
    fireEvent.click(screen.getByRole("button", { name: "Wickets" }));
    expect(screen.getAllByTestId("ball-row")).toHaveLength(1);
    expect(screen.getByRole("button", { name: "Wickets" }).getAttribute("aria-pressed")).toBe("true");
  });

  it("shows empty and loading states", () => {
    const { unmount } = render(<BallFeedView balls={[]} />);
    expect(screen.getByText("No balls bowled yet")).toBeTruthy();
    unmount();
    render(<BallFeedView balls={[]} loaded={false} />);
    expect(document.querySelector("[aria-busy='true']")).toBeTruthy();
  });
});

describe("Player Card triggers (B10)", () => {
  it("opens the bowler's and the batter's card from a feed ball", () => {
    render(<BallFeedView balls={[ball(1, { bowler: "JA Duffy", bowler_id: "d1", batter: "B Sai Sudharsan", batter_id: "s1" })]} />);
    expect(screen.getByTestId("ball-players").textContent).toBe("JA DuffytoB Sai Sudharsan");
    fireEvent.click(screen.getByRole("button", { name: "Player card: JA Duffy" }));
    expect(usePlayerCard.getState().playerId).toBe("d1");
    fireEvent.click(screen.getByRole("button", { name: "Player card: B Sai Sudharsan" }));
    expect(usePlayerCard.getState().playerId).toBe("s1");
    usePlayerCard.getState().close();
  });

  it("clubs latestSlot inside the latest ball row and moves it when the next ball arrives", () => {
    const { rerender } = render(
      <BallFeedView
        balls={balls.slice(0, 2)}
        latestSeq={2}
        latestSlot={<div data-testid="inline-field">Field preview</div>}
      />,
    );
    const rowsBefore = screen.getAllByTestId("ball-row");
    expect(rowsBefore[0].querySelector("[data-testid='inline-field']")).not.toBeNull();
    expect(rowsBefore[1].querySelector("[data-testid='inline-field']")).toBeNull();

    rerender(
      <BallFeedView
        balls={balls.slice(0, 3)}
        latestSeq={3}
        latestSlot={<div data-testid="inline-field">Field preview</div>}
      />,
    );
    const rowsAfter = screen.getAllByTestId("ball-row");
    expect(rowsAfter[0].querySelector("[data-testid='inline-field']")).not.toBeNull();
    expect(rowsAfter[1].querySelector("[data-testid='inline-field']")).toBeNull();
    expect(rowsAfter[2].querySelector("[data-testid='inline-field']")).toBeNull();
  });
});
