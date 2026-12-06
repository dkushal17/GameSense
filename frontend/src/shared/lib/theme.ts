import { STORAGE_KEYS } from "./config";

export type ThemeChoice = "light" | "dark" | "system";

const systemDark = () => typeof window.matchMedia === "function" && window.matchMedia("(prefers-color-scheme: dark)").matches;

/** Runs before paint (inlined in <head>) so the page never flashes the wrong theme. */
export const themeInitScript = `(function(){try{var t=localStorage.getItem("${STORAGE_KEYS.theme}");var d=t?t==="dark":window.matchMedia("(prefers-color-scheme: dark)").matches;document.documentElement.classList.toggle("dark",d)}catch(e){document.documentElement.classList.add("dark")}})()`;

/** The stored choice; no stored value means follow the system. */
export function readTheme(): ThemeChoice {
  const stored = localStorage.getItem(STORAGE_KEYS.theme);
  return stored === "light" || stored === "dark" ? stored : "system";
}

/** Stores the choice and applies it to the page. */
export function applyTheme(choice: ThemeChoice): void {
  if (choice === "system") localStorage.removeItem(STORAGE_KEYS.theme);
  else localStorage.setItem(STORAGE_KEYS.theme, choice);
  document.documentElement.classList.toggle("dark", choice === "system" ? systemDark() : choice === "dark");
}
