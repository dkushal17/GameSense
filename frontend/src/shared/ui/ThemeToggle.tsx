"use client";

import { useEffect, useState } from "react";

import { applyTheme } from "@/shared/lib/theme";

import { MoonIcon, SunIcon } from "./icons";

export function ThemeToggle() {
  const [dark, setDark] = useState<boolean | null>(null);

  useEffect(() => {
    const root = document.documentElement;
    setDark(root.classList.contains("dark"));
    // Settings can change the theme too: follow the page's class.
    const watch = new MutationObserver(() => setDark(root.classList.contains("dark")));
    watch.observe(root, { attributes: true, attributeFilter: ["class"] });
    return () => watch.disconnect();
  }, []);

  const toggle = () => applyTheme(document.documentElement.classList.contains("dark") ? "light" : "dark");

  return (
    <button
      type="button"
      onClick={toggle}
      aria-label={dark ? "Switch to light theme" : "Switch to dark theme"}
      className="inline-flex h-9 items-center justify-center gap-1.5 rounded-lg border border-line bg-surface px-3 text-xs font-semibold text-text transition-colors hover:bg-surface-2 focus-visible:ring-2 focus-visible:ring-brand focus-visible:outline-none"
    >
      {dark === true ? <SunIcon width={16} height={16} /> : <MoonIcon width={16} height={16} />}
      Theme
    </button>
  );
}
