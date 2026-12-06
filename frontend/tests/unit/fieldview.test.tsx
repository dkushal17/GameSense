import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { FieldBall, FieldView as FieldViewData } from "@/entities";
import { FieldView, ShotPopup } from "@/features/fieldview";
import { badgeLabel, bandName, extraLabel, popsUp, withoutTitle } from "@/features/fieldview/ShotPopup";
import { midAngle, outcomeLabel, point, wedge, zoneOpacity } from "@/features/fieldview/geometry";
import { type RestClient, queryString } from "@/shared/api/rest";
import { initialMatchState, useMatchStore } from "@/stores/matchStore";
import { defaultSettings, useSettings } from "@/stores/settingsStore";

import { ball as feedBall, ballMessage, detail, replay, snapshot } from "./fixtures";

const NAMES = ["Straight", "Long-off", "Extra cover", "Cover", "Point", "Backward point", "Third man", "Slips",
  "Behind the keeper", "Fine leg", "Long leg", "Backward square leg", "Square leg", "Mid-wicket", "Cow corner", "Long-on"];
const zones = NAMES.map((name, i) => ({
  id: i + 1,
  name,
  name_left: NAMES[(16 - i) % 16],
  start: (i * 22.5 - 11.25 + 360) % 360,
  end: i * 22.5 + 11.25,
}));

function fball(seq: number, o: Partial<FieldBall> = {}): FieldBall {
  return {
    seq, innings_no: 1, over_no: 0, label: `0.${seq}`, batter_id: "p1", batter: "Shubman Gill",
    bowler_id: "b1", bowler: "B Kumar", runs: 0, outcome: "dot", placed: true, approximate: true,
    angle: 67.5, distance: 0.36, zone: 4, zone_name: "Cover", ground_zone: 4, left_handed: false,
    text: "defended to cover", ...o,
  };
}

function view(o: Partial<FieldViewData> = {}): FieldViewData {
  const balls = [
    fball(1),
    fball(2, { runs: 4, outcome: "four", angle: 45, distance: 1, zone: 3, zone_name: "Extra cover", ground_zone: 3 }),
    fball(3, { runs: 6, outcome: "six", angle: 337.5, distance: 1.1, zone: 16, zone_name: "Long-on", ground_zone: 16 }),
    fball(4, { outcome: "wicket", angle: 0, distance: 0.8, zone: 1, zone_name: "Straight", ground_zone: 1 }),
    fball(5, { runs: 1, outcome: "runs", placed: false, angle: null, distance: null, zone: null, zone_name: null, ground_zone: null }),
  ];
  return {
    match_id: "m1", last_seq: 5, config_version: "zones_v1", innings_no: 1, innings: [1], has_placement: true,
    inner_ring: 0.5,
    boundary: {
      straight_m: 75,
      behind_m: 68,
      off_square_m: 71,
      leg_square_m: 71,
      inner_ring_m: 27.4,
      pitch_length_m: 20.12,
      illustrative: true,
      note: "Typical stadium dimensions (illustrative; exact rope placement varies by strip).",
    },
    zones,
    batters: [{ id: "p1", name: "Shubman Gill", left_handed: false }, { id: "p2", name: "B Sai Sudharsan", left_handed: true }],
    bowlers: [{ id: "b1", name: "B Kumar", left_handed: false }],
    phases: ["powerplay", "middle", "death"], balls,
    zone_totals: zones.map((z) => ({
      zone: z.id,
      runs: z.id === 3 ? 4 : z.id === 16 ? 6 : 0,
      balls: [1, 3, 4, 16].includes(z.id) ? 1 : 0,
      boundaries: z.id === 3 || z.id === 16 ? 1 : 0,
      runs_pct: z.id === 3 ? 40 : z.id === 16 ? 60 : 0,
    })),
    total_balls: 5, placed_balls: 4, unplaced_runs: 1, ...o,
  };
}

const settle = () => act(async () => { await new Promise((r) => setTimeout(r, 5)); });

function client(data: FieldViewData | (() => FieldViewData)) {
  const getFieldView = vi.fn(async () => (typeof data === "function" ? data() : data));
  return { getFieldView, client: { getFieldView } as unknown as RestClient };
}

describe("field geometry", () => {
  it("places angles clockwise from straight, bowler up", () => {
    expect(point(0, 1)).toEqual({ x: 0, y: -1 });
    expect(point(90, 1)).toEqual({ x: 1, y: 0 });
    expect(point(180, 0.5)).toEqual({ x: 0, y: 0.5 });
    expect(point(270, 1)).toEqual({ x: -1, y: 0 });
  });

  it("draws wedges and their middles, including the one across straight", () => {
    expect(wedge(0, 90)).toBe("M0 0L0 -1A1 1 0 0 1 1 0Z");
    expect(midAngle(348.75, 11.25)).toBe(0);
    expect(midAngle(56.25, 78.75)).toBe(67.5);
    expect(wedge(0, 0)).toContain(" 1 1 ");
  });

  it("shades zones on one hue by runs", () => {
    expect(zoneOpacity(0, 10)).toBe(0);
    expect(zoneOpacity(5, 0)).toBe(0);
    expect(zoneOpacity(10, 10)).toBe(0.35);
    expect(zoneOpacity(5, 10)).toBeLessThan(zoneOpacity(10, 10));
  });

  it("labels outcomes", () => {
    expect(outcomeLabel({ outcome: "runs", runs: 1 })).toBe("1 run");
    expect(outcomeLabel({ outcome: "runs", runs: 2 })).toBe("2 runs");
    expect(outcomeLabel({ outcome: "six", runs: 6 })).toBe("Six");
  });

  it("builds query strings without empty values", () => {
    expect(queryString({ innings: 1, batter: undefined, phase: "", outcome: "fours" })).toBe("?innings=1&outcome=fours");
    expect(queryString({})).toBe("");
  });
});

describe("FieldView", () => {
  beforeEach(() => {
    useMatchStore.setState({ ...initialMatchState, matchId: "m1", lastSeq: 5 });
  });
  afterEach(() => cleanup());

  async function show(data: FieldViewData | (() => FieldViewData), ball?: number) {
    const fake = client(data);
    render(<FieldView matchId="m1" ball={ball} client={fake.client} />);
    await settle();
    return fake;
  }

  it("draws one line per placed ball with a shape per outcome", async () => {
    await show(view());
    const shots = screen.getAllByTestId("shot");
    expect(shots.map((s) => s.getAttribute("data-outcome")).sort()).toEqual(["dot", "four", "six", "wicket"]);
    expect(shots.every((s) => s.getAttribute("data-approximate") === "true")).toBe(true);
    expect(shots.every((s) => s.querySelector("line")?.getAttribute("stroke-dasharray"))).toBe(true);
    const four = shots.find((s) => s.getAttribute("data-outcome") === "four")!;
    expect(four.querySelector("rect")).not.toBeNull(); // square marker
    expect(shots.find((s) => s.getAttribute("data-outcome") === "six")!.querySelector("path")).not.toBeNull();
    expect(screen.getByTestId("fieldview-summary").textContent).toContain("4 of 5 balls placed · 1 unplaced batter run");
  });

  it("shades zones by runs and lists them, busiest first", async () => {
    await show(view());
    const zone = (id: number) => screen.getAllByTestId("zone").find((z) => z.getAttribute("data-zone") === String(id))!;
    expect(Number(zone(16).getAttribute("fill-opacity"))).toBeGreaterThan(Number(zone(3).getAttribute("fill-opacity")));
    expect(zone(5).getAttribute("fill-opacity")).toBe("0");
    const rows = screen.getByTestId("zone-table").querySelectorAll("tbody tr");
    expect([...rows].map((r) => r.querySelector("td")!.textContent)).toEqual(["Long-on", "Extra cover", "Straight", "Cover"]);
  });

  it("tapping a zone lists its balls", async () => {
    await show(view());
    fireEvent.click(screen.getAllByTestId("zone").find((z) => z.getAttribute("data-zone") === "3")!);
    const card = screen.getByTestId("zone-card");
    expect(card.textContent).toContain("Extra cover");
    expect(card.textContent).toContain("4 runs (40%)");
    expect(card.querySelectorAll("li")).toHaveLength(1);
    fireEvent.click(screen.getByText("All zones"));
    expect(screen.queryByTestId("zone-card")).toBeNull();
  });

  it("shows a ball's details on hover", async () => {
    await show(view());
    const six = screen.getAllByTestId("shot").find((s) => s.getAttribute("data-outcome") === "six")!;
    fireEvent.mouseEnter(six.lastElementChild!);
    const tip = screen.getByTestId("shot-tip");
    expect(tip.textContent).toContain("Six");
    expect(tip.textContent).toContain("Long-on (approx.)");
    fireEvent.mouseLeave(six.lastElementChild!);
    expect(screen.queryByTestId("shot-tip")).toBeNull();
  });

  it("highlights the ball opened from the feed", async () => {
    await show(view(), 2);
    const opacity = (seq: number) =>
      screen.getAllByTestId("shot").find((s) => s.getAttribute("data-seq") === String(seq))!.getAttribute("opacity");
    expect(opacity(2)).toBe("1");
    expect(opacity(3)).toBe("0.2");
  });

  it("sends filters to the API and mirrors names for a left-hander", async () => {
    const fake = await show(view());
    expect(screen.queryByTestId("hand-tag")).toBeNull(); // all batters: no single hand
    fireEvent.change(screen.getByLabelText("Batter"), { target: { value: "p2" } });
    await settle();
    expect(fake.getFieldView).toHaveBeenLastCalledWith("m1", { batter: "p2" });
    expect(screen.getByTestId("hand-tag").textContent).toBe("LHB");
    expect(screen.getByText(/Left-hander: the field is mirrored/)).toBeTruthy();
    expect(screen.getByTestId("zone-table").textContent).toContain("Mid-wicket"); // zone 3 for a left-hander
    fireEvent.change(screen.getByLabelText("Phase"), { target: { value: "death" } });
    fireEvent.change(screen.getByLabelText("Outcome"), { target: { value: "sixes" } });
    fireEvent.change(screen.getByLabelText("Bowler"), { target: { value: "b1" } });
    await settle();
    expect(fake.getFieldView).toHaveBeenLastCalledWith("m1", { batter: "p2", phase: "death", outcome: "sixes", bowler: "b1" });
    fireEvent.change(screen.getByLabelText("Outcome"), { target: { value: "all" } });
    await settle();
    expect(fake.getFieldView).toHaveBeenLastCalledWith("m1", { batter: "p2", phase: "death", outcome: undefined, bowler: "b1" });
  });

  it("refetches when a live ball arrives and animates it", async () => {
    vi.useFakeTimers();
    let seq = 5;
    const fake = client(() => view({ last_seq: seq, balls: [...view().balls, fball(seq, { outcome: "four", runs: 4, angle: 90, distance: 1 })] }));
    render(<FieldView matchId="m1" client={fake.client} />);
    await act(async () => { await vi.advanceTimersByTimeAsync(0); });
    expect(fake.getFieldView).toHaveBeenCalledTimes(1);
    seq = 6;
    act(() => useMatchStore.setState({ lastSeq: 6 }));
    await act(async () => { await vi.advanceTimersByTimeAsync(1000); });
    expect(fake.getFieldView).toHaveBeenCalledTimes(2);
    const newest = screen.getAllByTestId("shot").find((s) => s.getAttribute("data-seq") === "6")!;
    expect(newest.getAttribute("class")).toContain("animate-shot-in");
    vi.useRealTimers();
  });

  it("shows the list view", async () => {
    await show(view());
    fireEvent.click(screen.getByText("Show as list"));
    const items = screen.getByTestId("ball-list").querySelectorAll("li");
    expect(items).toHaveLength(5);
    expect(items[0].textContent).toContain("No position in commentary");
  });

  it("shows boundary dimensions around the ground and summary strip", async () => {
    await show(view());
    expect(screen.getByTestId("boundary-dimensions").textContent).toContain("75 m straight");
    expect(screen.getByTestId("boundary-dimensions").textContent).toContain("71 m off");
    expect(screen.getByTestId("boundary-dimensions-svg").textContent).toContain("75m straight");
    expect(screen.queryAllByTestId("fielder-pin")).toHaveLength(0);
  });

  it("explains missing commentary, an unstarted match and errors", async () => {
    await show(view({ has_placement: false }));
    expect(screen.getByRole("status").textContent).toContain("No commentary for this match yet");
    cleanup();
    await show(view({ innings_no: null, innings: [], balls: [] }));
    expect(screen.getByRole("status").textContent).toContain("starts with the first ball");
    cleanup();
    const getFieldView = vi.fn(async () => { throw new Error("boom"); });
    render(<FieldView matchId="m1" client={{ getFieldView } as unknown as RestClient} />);
    await settle();
    expect(screen.getByRole("alert").textContent).toContain("Something went wrong.");
  });
});

describe("per-ball shot pop-up (PT.36)", () => {
  const store = () => useMatchStore.getState();
  const popup = () => screen.queryByTestId("shot-popup");

  beforeEach(() => {
    useMatchStore.setState(initialMatchState);
    store().start("m1");
  });
  afterEach(() => cleanup());

  it("never pops up for history", async () => {
    const fake = client(view());
    render(<ShotPopup matchId="m1" client={fake.client} />);
    act(() => store().receive(snapshot(5)));
    await settle();
    expect(popup()).toBeNull();
    expect(fake.getFieldView).not.toHaveBeenCalled();
  });

  it("shows only the live ball's shot, and the next ball replaces it", async () => {
    const fake = client(view());
    render(<ShotPopup matchId="m1" client={fake.client} />);
    act(() => store().receive(snapshot(1)));
    act(() => store().receive(ballMessage(2)));
    await settle();
    expect(fake.getFieldView).toHaveBeenLastCalledWith("m1", { innings: 1 });
    expect(popup()?.dataset.seq).toBe("2");
    expect(screen.getAllByTestId("shot").map((s) => s.dataset.seq)).toEqual(["2"]);
    const outcome = () => screen.getByTestId("shot-popup-outcome").textContent;
    expect(outcome()).toBe("0.2Four· Extra cover");
    // Field and outcome only: no names, commentary or links.
    expect(popup()?.textContent).not.toContain("Shubman Gill");
    expect(popup()?.textContent).not.toContain("B Kumar");
    expect(screen.queryByRole("link")).toBeNull();

    act(() => store().receive(ballMessage(3)));
    await settle();
    expect(screen.getAllByTestId("shot-popup")).toHaveLength(1);
    expect(popup()?.dataset.seq).toBe("3");
    expect(screen.getAllByTestId("shot").map((s) => s.dataset.seq)).toEqual(["3"]);
  });

  it("says when the commentary names no position", async () => {
    render(<ShotPopup matchId="m1" client={client(view()).client} />);
    act(() => store().receive(snapshot(4)));
    act(() => store().receive(ballMessage(5)));
    await settle();
    expect(screen.queryAllByTestId("shot")).toHaveLength(0);
    expect(screen.getByTestId("shot-popup-outcome").textContent).toBe("0.51 run");
  });

  it("draws an unplaced wicket at the stumps", async () => {
    const data = view();
    data.balls[3] = fball(4, { outcome: "wicket", placed: false, angle: null, distance: null, zone: null, zone_name: null, ground_zone: null });
    render(<ShotPopup matchId="m1" client={client(data).client} />);
    act(() => store().receive(snapshot(3)));
    act(() => store().receive(ballMessage(4)));
    await settle();
    expect(screen.getByTestId("stumps-wicket").dataset.seq).toBe("4");
    expect(screen.getByTestId("shot-popup-outcome").textContent).toBe("0.4Wicket· At the stumps");
  });

  it("stays visible until the next ball is played, and hides on close, restart, or explicit timeout", async () => {
    render(<ShotPopup matchId="m1" client={client(view()).client} />);
    act(() => store().receive(snapshot(1)));
    act(() => store().receive(ballMessage(2)));
    await settle();
    expect(popup()?.dataset.seq).toBe("2");

    // Without an explicit timeout it does not auto-hide while waiting for the next ball.
    await act(async () => { await new Promise((r) => setTimeout(r, 80)); });
    expect(popup()?.dataset.seq).toBe("2");

    // Playing the next ball replaces it (or makes it vanish when Alert balls mode skips the new ball).
    act(() => useSettings.getState().setPopupMode("alerts"));
    act(() => store().receive(ballMessage(3)));
    await settle();
    expect(popup()).toBeNull();

    act(() => useSettings.getState().setPopupMode("every"));
    act(() => store().receive(ballMessage(4)));
    await settle();
    fireEvent.click(screen.getByRole("button", { name: "Close shot" }));
    expect(popup()).toBeNull();

    act(() => store().receive(ballMessage(5)));
    await settle();
    expect(popup()).not.toBeNull();
    act(() => store().receive(snapshot(0)));
    expect(popup()).toBeNull();

    vi.useFakeTimers();
    try {
      cleanup();
      useMatchStore.setState(initialMatchState);
      store().start("m1");
      render(<ShotPopup matchId="m1" client={client(view()).client} showMs={60} />);
      act(() => store().receive(snapshot(1)));
      act(() => store().receive(ballMessage(2)));
      await act(async () => { await vi.advanceTimersByTimeAsync(0); });
      expect(popup()).not.toBeNull();
      await act(async () => { await vi.advanceTimersByTimeAsync(70); });
      expect(popup()).toBeNull();
    } finally {
      vi.useRealTimers();
    }
  });

  it("pops up a wide with no shot", async () => {
    render(<ShotPopup matchId="m1" client={client(view()).client} />);
    act(() => store().receive(snapshot(5)));
    const wide = feedBall(6, { chip: "wd", runs: 1, is_extra: true, text: "1 wide, down leg" });
    act(() => store().receive({ type: "ball", seq: 6, ball: wide, match: detail(6), replay: replay({ position: 6 }) }));
    await settle();
    expect(popup()?.dataset.outcome).toBe("extra");
    expect(screen.queryAllByTestId("shot")).toHaveLength(0);
    expect(screen.getByTestId("shot-popup-outcome").textContent).toBe("0.6Wide· No shot");
    expect(extraLabel({ chip: "5wd", runs: 5 })).toBe("Wide (5)");
    expect(extraLabel({ chip: "nb", runs: 1 })).toBe("Extra");
  });

  const BANDS = [
    { name: "Low", min: 0, max: 39 },
    { name: "Medium", min: 40, max: 59 },
    { name: "High", min: 60, max: 79 },
    { name: "Extreme", min: 80, max: 100 },
  ];

  it("shows a pressure alert on the same card, coloured by band", async () => {
    render(<ShotPopup matchId="m1" client={client(view()).client} />);
    act(() => store().receive(snapshot(0)));
    const plain = ballMessage(1);
    act(() => store().receive(plain));
    await settle();
    expect(screen.queryByTestId("shot-popup-pressure")).toBeNull();

    const alert = { type: "pressure", title: "Pressure High", text: "2 dot balls in a row." };
    const msg = ballMessage(2);
    msg.ball = { ...msg.ball, alerts: [{ type: "four", title: "Four", text: "x" }, alert] };
    msg.match = { ...msg.match, insights: { pressure_bands: BANDS } as never };
    act(() => store().receive(msg));
    await settle();
    expect(screen.getAllByTestId("shot-popup")).toHaveLength(1);
    const line = screen.getByTestId("shot-popup-pressure");
    expect(line.textContent).toBe("Pressure High2 dot balls in a row.");
    expect(line.style.borderLeftColor).toBe("var(--band-2)");
    expect(bandName("Pressure Extreme", BANDS)).toBe("Extreme");
    expect(bandName("Pressure ?", BANDS)).toBe("");
    expect(withoutTitle("Pressure High: 2 dots.", "Pressure High")).toBe("2 dots.");
  });

  it("tags the batter's hand, also for a wide", async () => {
    const data = view();
    data.balls[1] = { ...data.balls[1], left_handed: true, batter: "B Sai Sudharsan", batter_id: "p2" };
    data.balls.splice(2, 1); // seq 3 is a wide below: not in the Field View
    render(<ShotPopup matchId="m1" client={client(data).client} />);
    act(() => store().receive(snapshot(0)));
    act(() => store().receive(ballMessage(1)));
    await settle();
    expect(screen.getByTestId("hand-tag").textContent).toBe("RHB");
    act(() => store().receive(ballMessage(2)));
    await settle();
    expect(screen.getByTestId("hand-tag").textContent).toBe("LHB");
    const wide = feedBall(9, { chip: "wd", batter: "B Sai Sudharsan", is_extra: true });
    act(() => store().receive({ type: "ball", seq: 3, ball: { ...wide, seq: 3 }, match: detail(3), replay: replay({ position: 3 }) }));
    await settle();
    expect(popup()?.dataset.outcome).toBe("extra");
    expect(screen.getByTestId("hand-tag").textContent).toBe("LHB");
  });

  it("stays quiet when the field view cannot load", async () => {
    const getFieldView = vi.fn(async () => { throw new Error("down"); });
    render(<ShotPopup matchId="m1" client={{ getFieldView } as unknown as RestClient} />);
    act(() => store().receive(snapshot(1)));
    act(() => store().receive(ballMessage(2)));
    await settle();
    expect(popup()).toBeNull();
  });
});

describe("alerts on the pop-up and settings (PT.46)", () => {
  const store = () => useMatchStore.getState();
  const popup = () => screen.queryByTestId("shot-popup");
  const badges = () => screen.queryAllByTestId("shot-popup-badge").map((b) => b.textContent);
  const BANDS = [
    { name: "Low", min: 0, max: 39 },
    { name: "Medium", min: 40, max: 59 },
    { name: "High", min: 60, max: 79 },
    { name: "Extreme", min: 80, max: 100 },
  ];
  const ALERTS = {
    wicket: { type: "wicket", title: "Wicket!", text: "Shubman Gill b Kumar 12 (9). Score 30/1" },
    four: { type: "four", title: "Four", text: "Gill hits Kumar for four" },
    six: { type: "six", title: "Six!", text: "Gill hits Kumar for six" },
    fifty: { type: "fifty", title: "Fifty for Gill", text: "Gill reaches 50 off 30 balls" },
    hundred: { type: "hundred", title: "Hundred for Gill", text: "Gill reaches 100 off 58 balls" },
    five_for: { type: "five_for", title: "Five-for: Kumar", text: "Kumar has 5/20" },
    pressure: { type: "pressure", title: "Pressure Extreme", text: "Pressure Extreme: 3 wickets in 2 overs." },
  };
  const send = (seq: number, alerts: { type: string; title: string; text: string }[] = []) => {
    const msg = ballMessage(seq);
    msg.ball = { ...msg.ball, alerts };
    msg.match = { ...msg.match, insights: { pressure_bands: BANDS } as never };
    act(() => store().receive(msg));
  };

  beforeEach(() => {
    useMatchStore.setState(initialMatchState);
    useSettings.setState(defaultSettings);
    localStorage.clear();
    store().start("m1");
    act(() => store().receive(snapshot(0)));
  });
  afterEach(() => {
    cleanup();
    useSettings.setState(defaultSettings);
  });

  it("shows a badge for each alert, with the detail lines", async () => {
    render(<ShotPopup matchId="m1" client={client(view()).client} />);
    send(1, Object.values(ALERTS));
    await settle();
    expect(badges()).toEqual(["Wicket", "Four", "Six", "Fifty", "Hundred", "Five-for", "Extreme pressure"]);
    const details = screen.getAllByTestId("shot-popup-detail");
    expect(details.map((d) => d.dataset.type)).toEqual(["wicket", "fifty", "hundred", "five_for"]);
    expect(details[1].textContent).toBe("Gill reaches 50 off 30 balls");
    expect(screen.getByTestId("shot-popup-pressure").textContent).toBe("Pressure Extreme3 wickets in 2 overs.");
    const pressure = screen.getAllByTestId("shot-popup-badge").at(-1)!;
    expect(pressure.style.background).toBe("var(--band-3)");
    expect(badgeLabel({ type: "pressure", title: "Pressure ?" }, BANDS)).toBe("High pressure");
    expect(badgeLabel({ type: "new_kind", title: "Something" }, BANDS)).toBe("Something");
  });

  it("hides switched-off types, also when turned off while showing", async () => {
    useSettings.getState().setAlertType("four", false);
    render(<ShotPopup matchId="m1" client={client(view()).client} />);
    send(1, [ALERTS.four, ALERTS.fifty]);
    await settle();
    expect(badges()).toEqual(["Fifty"]);
    act(() => useSettings.getState().setAlertType("fifty", false));
    expect(screen.queryByTestId("shot-popup-badges")).toBeNull();
    expect(screen.queryByTestId("shot-popup-detail")).toBeNull();
    expect(popup()).not.toBeNull(); // every ball still shows the shot
  });

  it("'alert balls only' skips plain balls and balls whose alerts are off", async () => {
    useSettings.getState().setPopupMode("alerts");
    useSettings.getState().setAlertType("four", false);
    const fake = client(view());
    render(<ShotPopup matchId="m1" client={fake.client} />);
    send(1);
    await settle();
    expect(popup()).toBeNull();
    send(2, [ALERTS.four]);
    await settle();
    expect(popup()).toBeNull();
    expect(fake.getFieldView).not.toHaveBeenCalled();
    send(3, [ALERTS.six]);
    await settle();
    expect(popup()?.dataset.seq).toBe("3");
    expect(badges()).toEqual(["Six"]);
  });

  it("is silent with the mode off or the match unfollowed", async () => {
    const fake = client(view());
    render(<ShotPopup matchId="m1" client={fake.client} />);
    send(1, [ALERTS.wicket]);
    await settle();
    expect(popup()).not.toBeNull();
    act(() => useSettings.getState().setPopupMode("off"));
    expect(popup()).toBeNull();
    send(2, [ALERTS.wicket]);
    await settle();
    expect(popup()).toBeNull();

    act(() => {
      useSettings.getState().setPopupMode("every");
      useSettings.getState().setFollowed("m1", false);
    });
    send(3, [ALERTS.six]);
    await settle();
    expect(popup()).toBeNull();
    expect(fake.getFieldView).toHaveBeenCalledTimes(1);
    expect(popsUp({ alerts: [] }, "m2", useSettings.getState())).toBe(true); // other matches still followed

    act(() => useSettings.getState().setFollowed("m1", true));
    send(4);
    await settle();
    expect(popup()?.dataset.seq).toBe("4");
  });

  it("shows each (match, seq) once", async () => {
    const fake = client(view());
    render(<ShotPopup matchId="m1" client={fake.client} showMs={60} />);
    send(1);
    await settle();
    await act(async () => { await new Promise((r) => setTimeout(r, 90)); });
    expect(popup()).toBeNull();
    send(1); // the same delivery again
    await settle();
    expect(popup()).toBeNull();
    expect(fake.getFieldView).toHaveBeenCalledTimes(1);
  });

  describe("desktop notifications", () => {
    const shown: { title: string; body: string; tag: string }[] = [];
    let visibility: DocumentVisibilityState = "hidden";
    beforeEach(() => {
      shown.length = 0;
      visibility = "hidden";
      class FakeNotification {
        static permission = "granted";
        constructor(title: string, o: { body: string; tag: string }) {
          shown.push({ title, ...o });
        }
      }
      vi.stubGlobal("Notification", FakeNotification);
      vi.spyOn(document, "visibilityState", "get").mockImplementation(() => visibility);
    });
    afterEach(() => {
      vi.unstubAllGlobals();
      vi.restoreAllMocks();
    });

    it("notify only for alert balls, when opted in and the tab is hidden", async () => {
      render(<ShotPopup matchId="m1" client={client(view()).client} />);
      send(1, [ALERTS.six]); // not opted in
      await settle();
      useSettings.getState().setNotify(true);
      send(2); // no alert
      await settle();
      expect(shown).toEqual([]);
      send(3, [ALERTS.wicket, ALERTS.pressure]);
      await settle();
      expect(shown).toEqual([
        { title: "Wicket!", body: `0.3 · ${ALERTS.wicket.text} · ${ALERTS.pressure.text}`, tag: "m1:3" },
      ]);
      visibility = "visible";
      send(4, [ALERTS.six]);
      await settle();
      expect(shown).toHaveLength(1);
    });
  });
});
