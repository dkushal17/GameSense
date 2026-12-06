import { useEffect } from "react";
import { create } from "zustand";
import { createJSONStorage, persist } from "zustand/middleware";

import { ALERT_TYPES, type AlertType, STORAGE_KEYS } from "@/shared/lib/config";

/** When the per-ball field pop-up shows (B7, B9). */
export type PopupMode = "every" | "alerts" | "off";

export interface SettingsValues {
  /** Matches the user stopped following; every match is followed by default. */
  unfollowed: string[];
  popupMode: PopupMode;
  alertTypes: Record<AlertType, boolean>;
  /** Desktop notifications for alert balls while the tab is hidden (opt-in). */
  notify: boolean;
  /** "auto" (the browser's zone) or an IANA zone, for the start time on Info. */
  timeZone: string;
}

export interface SettingsState extends SettingsValues {
  setFollowed: (matchId: string, followed: boolean) => void;
  setPopupMode: (mode: PopupMode) => void;
  setAlertType: (type: AlertType, on: boolean) => void;
  setNotify: (on: boolean) => void;
  setTimeZone: (zone: string) => void;
}

export const defaultSettings: SettingsValues = {
  unfollowed: [],
  popupMode: "every",
  alertTypes: Object.fromEntries(ALERT_TYPES.map((a) => [a.type, true])) as Record<AlertType, boolean>,
  notify: false,
  timeZone: "auto",
};

/** Alert and display preferences (P6.1, P6.2), kept in the browser. */
export const useSettings = create<SettingsState>()(
  persist(
    (set) => ({
      ...defaultSettings,
      setFollowed: (matchId, followed) =>
        set((s) => ({
          unfollowed: followed ? s.unfollowed.filter((id) => id !== matchId) : [...new Set([...s.unfollowed, matchId])],
        })),
      setPopupMode: (popupMode) => set({ popupMode }),
      setAlertType: (type, on) => set((s) => ({ alertTypes: { ...s.alertTypes, [type]: on } })),
      setNotify: (notify) => set({ notify }),
      setTimeZone: (timeZone) => set({ timeZone }),
    }),
    {
      name: STORAGE_KEYS.settings,
      version: 1,
      storage: createJSONStorage(() => localStorage),
      // Read after mount, so the server render and the first client render agree.
      skipHydration: true,
      // A type added later starts switched on.
      merge: (stored, current) => {
        const s = (stored ?? {}) as Partial<SettingsValues>;
        return { ...current, ...s, alertTypes: { ...current.alertTypes, ...s.alertTypes } };
      },
    },
  ),
);

/** Loads stored settings once the page has mounted. */
export function useHydrateSettings(): void {
  useEffect(() => {
    if (!useSettings.persist.hasHydrated()) void useSettings.persist.rehydrate();
  }, []);
}

export const isFollowed = (s: Pick<SettingsValues, "unfollowed">, matchId: string): boolean => !s.unfollowed.includes(matchId);

/** The ball's alerts the user has switched on (unknown types show). */
export function enabledAlerts<T extends { type: string }>(alerts: T[], types: Record<string, boolean>): T[] {
  return alerts.filter((a) => types[a.type] !== false);
}
