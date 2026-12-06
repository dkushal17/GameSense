import { act, cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { SettingsButton } from "@/features/settings";
import { STORAGE_KEYS } from "@/shared/lib/config";
import { askNotify, canNotify, notifyIfHidden } from "@/shared/lib/notify";
import { applyTheme, readTheme } from "@/shared/lib/theme";
import { ThemeToggle } from "@/shared/ui/ThemeToggle";
import { defaultSettings, enabledAlerts, isFollowed, useSettings } from "@/stores/settingsStore";

const settings = () => useSettings.getState();
const stored = () => JSON.parse(localStorage.getItem(STORAGE_KEYS.settings) ?? "null")?.state;

function stubNotification(permission: NotificationPermission, answer: NotificationPermission = permission) {
  const shown: string[] = [];
  class FakeNotification {
    static permission = permission;
    static requestPermission = vi.fn(async () => answer);
    constructor(title: string) {
      shown.push(title);
    }
  }
  vi.stubGlobal("Notification", FakeNotification);
  return { shown, request: FakeNotification.requestPermission };
}

beforeEach(() => {
  localStorage.clear();
  useSettings.setState(defaultSettings);
  document.documentElement.classList.remove("dark");
});
afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

describe("settings store (PT.46)", () => {
  it("defaults: followed, every ball, all alerts on, no notifications, device time zone", () => {
    expect(isFollowed(settings(), "m1")).toBe(true);
    expect(settings().popupMode).toBe("every");
    expect(Object.values(settings().alertTypes).every(Boolean)).toBe(true);
    expect(Object.keys(settings().alertTypes)).toHaveLength(7);
    expect(settings().timeZone).toBe("auto");
    expect(settings().notify).toBe(false);
  });

  it("persists every preference and reads it back", async () => {
    settings().setFollowed("m1", false);
    settings().setFollowed("m1", false);
    settings().setPopupMode("alerts");
    settings().setAlertType("pressure", false);
    settings().setNotify(true);
    settings().setTimeZone("Asia/Kolkata");
    expect(stored()).toMatchObject({
      unfollowed: ["m1"],
      popupMode: "alerts",
      notify: true,
      timeZone: "Asia/Kolkata",
    });
    expect(stored().alertTypes.pressure).toBe(false);

    useSettings.setState(defaultSettings, false);
    localStorage.setItem(
      STORAGE_KEYS.settings,
      JSON.stringify({ state: { unfollowed: ["m1"], popupMode: "off", alertTypes: { six: false } }, version: 1 }),
    );
    await useSettings.persist.rehydrate();
    expect(isFollowed(settings(), "m1")).toBe(false);
    expect(settings().popupMode).toBe("off");
    // A type missing from storage (added later) stays on.
    expect(settings().alertTypes).toMatchObject({ six: false, four: true, pressure: true });

    settings().setFollowed("m1", true);
    expect(isFollowed(settings(), "m1")).toBe(true);
  });

  it("filters a ball's alerts by the switched-on types", () => {
    const alerts = [{ type: "four" }, { type: "pressure" }, { type: "later_kind" }];
    expect(enabledAlerts(alerts, { four: false, pressure: true })).toEqual([{ type: "pressure" }, { type: "later_kind" }]);
  });
});

describe("notifications helper", () => {
  it("notifies only when opted in, allowed and the tab is hidden", () => {
    const { shown } = stubNotification("granted");
    const hidden = vi.spyOn(document, "visibilityState", "get").mockReturnValue("hidden");
    expect(notifyIfHidden(false, "a", "b", "t")).toBe(false);
    expect(notifyIfHidden(true, "Wicket!", "b", "t")).toBe(true);
    hidden.mockReturnValue("visible");
    expect(notifyIfHidden(true, "c", "b", "t")).toBe(false);
    expect(shown).toEqual(["Wicket!"]);
    stubNotification("denied");
    hidden.mockReturnValue("hidden");
    expect(notifyIfHidden(true, "d", "b", "t")).toBe(false);
  });

  it("asks for permission once needed", async () => {
    expect(await askNotify()).toBe(canNotify()); // jsdom has no Notification
    const granted = stubNotification("granted");
    expect(await askNotify()).toBe(true);
    expect(granted.request).not.toHaveBeenCalled();
    const asked = stubNotification("default", "denied");
    expect(await askNotify()).toBe(false);
    expect(asked.request).toHaveBeenCalledOnce();
  });
});

describe("theme helper", () => {
  it("stores light/dark, clears for system and applies the class", () => {
    vi.stubGlobal("matchMedia", (q: string) => ({ matches: q.includes("dark") }));
    expect(readTheme()).toBe("system");
    applyTheme("light");
    expect(readTheme()).toBe("light");
    expect(document.documentElement.classList.contains("dark")).toBe(false);
    expect(localStorage.getItem(STORAGE_KEYS.theme)).toBe("light");
    applyTheme("dark");
    expect(readTheme()).toBe("dark");
    expect(document.documentElement.classList.contains("dark")).toBe(true);
    applyTheme("light");
    applyTheme("system"); // the system prefers dark here
    expect(localStorage.getItem(STORAGE_KEYS.theme)).toBeNull();
    expect(document.documentElement.classList.contains("dark")).toBe(true);
  });

  it("the header toggle follows a theme picked elsewhere", async () => {
    render(<ThemeToggle />);
    expect(screen.getByRole("button").getAttribute("aria-label")).toBe("Switch to dark theme");
    await act(async () => applyTheme("dark"));
    expect(screen.getByRole("button").getAttribute("aria-label")).toBe("Switch to light theme");
    fireEvent.click(screen.getByRole("button"));
    expect(readTheme()).toBe("light");
  });
});

describe("Settings sheet", () => {
  const open = () => {
    render(<SettingsButton matchId="m1" />);
    fireEvent.click(screen.getByRole("button", { name: "Settings" }));
    return screen.getByRole("dialog", { name: "Settings" });
  };
  const sw = (name: string) => screen.getByRole("switch", { name });

  it("follows, sets the mode and switches alert types", () => {
    const sheet = open();
    expect(within(sheet).getAllByRole("switch")).toHaveLength(9); // follow + 7 types + notifications
    fireEvent.click(screen.getByRole("radio", { name: "Alert balls" }));
    expect(settings().popupMode).toBe("alerts");
    expect(screen.getByRole("radio", { name: "Alert balls" }).getAttribute("aria-checked")).toBe("true");

    fireEvent.click(sw("Sixes"));
    expect(settings().alertTypes.six).toBe(false);
    expect(sw("Sixes").getAttribute("aria-checked")).toBe("false");

    fireEvent.click(sw("Follow this match"));
    expect(isFollowed(settings(), "m1")).toBe(false);
    expect((sw("Fours") as HTMLButtonElement).disabled).toBe(true);
    expect((screen.getByRole("radio", { name: "Off" }) as HTMLButtonElement).disabled).toBe(true);
    fireEvent.click(sw("Follow this match"));
    expect(isFollowed(settings(), "m1")).toBe(true);
  });

  it("picks the theme and time zone", () => {
    vi.stubGlobal("matchMedia", () => ({ matches: false }));
    localStorage.setItem(STORAGE_KEYS.theme, "dark");
    open();
    expect(screen.getByRole("radio", { name: "Dark" }).getAttribute("aria-checked")).toBe("true");
    fireEvent.click(screen.getByRole("radio", { name: "Light" }));
    expect(readTheme()).toBe("light");
    fireEvent.click(screen.getByRole("radio", { name: "System" }));
    expect(readTheme()).toBe("system");
    fireEvent.change(screen.getByRole("combobox", { name: "Time zone on Info" }), { target: { value: "Asia/Kolkata" } });
    expect(settings().timeZone).toBe("Asia/Kolkata");
  });

  it("turns notifications on only with the browser's permission", async () => {
    const { request } = stubNotification("default", "denied");
    open();
    await act(async () => fireEvent.click(sw("Desktop notifications")));
    expect(request).toHaveBeenCalledOnce();
    expect(settings().notify).toBe(false);
    expect(screen.getByRole("alert").textContent).toContain("blocked");

    stubNotification("granted");
    await act(async () => fireEvent.click(sw("Desktop notifications")));
    expect(settings().notify).toBe(true);
    expect(screen.queryByRole("alert")).toBeNull();
    await act(async () => fireEvent.click(sw("Desktop notifications")));
    expect(settings().notify).toBe(false);
  });

  it("says when the browser has no notifications", () => {
    open();
    expect((sw("Desktop notifications") as HTMLButtonElement).disabled).toBe(true);
    expect(screen.getByText("This browser does not support notifications.")).toBeTruthy();
  });

  it("closes on Escape, the backdrop and the close button", () => {
    open();
    fireEvent.keyDown(window, { key: "Escape" });
    expect(screen.queryByRole("dialog")).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Settings" }));
    fireEvent.click(screen.getByTestId("settings-backdrop"));
    expect(screen.queryByRole("dialog")).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Settings" }));
    fireEvent.click(screen.getByRole("button", { name: "Close settings" }));
    expect(screen.queryByRole("dialog")).toBeNull();
  });
});
