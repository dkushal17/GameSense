/** Backend location. Override with NEXT_PUBLIC_API_URL (e.g. http://192.168.1.5:8000). */
export const API_URL = (process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000").replace(/\/$/, "");

export function wsUrl(path: string, apiUrl: string = API_URL): string {
  return apiUrl.replace(/^http/, "ws") + path;
}

/** Client timing (ms). The server sends a heartbeat every 15 s. */
export const SOCKET = {
  backoffBaseMs: 500,
  backoffMaxMs: 10_000,
  staleAfterMs: 35_000,
} as const;

/** Refresh scorecard/charts at most this often while balls stream in. */
export const DERIVED_REFRESH_MS = 600;

/** Replay speeds offered in the control bar (multiples of real time). */
export const REPLAY_SPEEDS = [1, 10, 30, 60, 120] as const;

/** Ball alerts the server sends (`config/alerts.yaml`), in the order Settings lists them (B9). */
export const ALERT_TYPES = [
  { type: "wicket", label: "Wickets" },
  { type: "four", label: "Fours" },
  { type: "six", label: "Sixes" },
  { type: "fifty", label: "Fifties" },
  { type: "hundred", label: "Hundreds" },
  { type: "five_for", label: "Five-wicket hauls" },
  { type: "pressure", label: "Pressure High or Extreme" },
] as const;

export type AlertType = (typeof ALERT_TYPES)[number]["type"];

/** Time zones offered for the start time on Info; "auto" is the browser's own. */
export const TIME_ZONES = [
  { id: "auto", label: "This device" },
  { id: "Asia/Kolkata", label: "India (IST)" },
  { id: "UTC", label: "UTC" },
  { id: "Europe/London", label: "London" },
  { id: "Asia/Dubai", label: "Dubai" },
  { id: "Australia/Sydney", label: "Sydney" },
  { id: "America/New_York", label: "New York" },
] as const;

/** Browser storage keys. */
export const STORAGE_KEYS = {
  theme: "cricinsights-theme",
  settings: "cricinsights-settings",
} as const;

/** The report's share image (A4, PA.5): a portrait card drawn in the browser. */
export const SHARE_CARD = {
  width: 1080,
  height: 1350,
  padding: 72,
  font: "system-ui, -apple-system, 'Segoe UI', Roboto, sans-serif",
  colors: { background: "#0f1413", panel: "#262b2a", text: "#dee4e1", muted: "#bcc9c6", brand: "#6bd8cb", up: "#6bd8cb", down: "#ffaaaa" },
} as const;
