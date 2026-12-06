"use client";

import { useEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";

import { cn } from "@/shared/lib/cn";
import { ALERT_TYPES, TIME_ZONES } from "@/shared/lib/config";
import { askNotify, canNotify } from "@/shared/lib/notify";
import { applyTheme, readTheme, type ThemeChoice } from "@/shared/lib/theme";
import { CloseIcon, GearIcon } from "@/shared/ui/icons";
import { isFollowed, type PopupMode, useHydrateSettings, useSettings } from "@/stores/settingsStore";

const MODES: { id: PopupMode; label: string }[] = [
  { id: "every", label: "Every ball" },
  { id: "alerts", label: "Alert balls" },
  { id: "off", label: "Off" },
];

const THEMES: { id: ThemeChoice; label: string }[] = [
  { id: "light", label: "Light" },
  { id: "dark", label: "Dark" },
  { id: "system", label: "System" },
];

/** Gear in the score header; opens the Settings sheet (P6.1, P6.2). */
export function SettingsButton({ matchId }: { matchId: string }) {
  const [open, setOpen] = useState(false);
  useHydrateSettings();
  return (
    <>
      <button
        type="button"
        onClick={() => setOpen(true)}
        aria-label="Settings"
        aria-haspopup="dialog"
        className="inline-flex size-8 items-center justify-center rounded-full text-muted hover:bg-surface-2 hover:text-text"
        data-testid="settings-button"
      >
        <GearIcon width={18} height={18} />
      </button>
      {open && <SettingsSheet matchId={matchId} onClose={() => setOpen(false)} />}
    </>
  );
}

/** Follow the match, choose which balls pop up and which alerts they show, theme and time zone. */
export function SettingsSheet({ matchId, onClose }: { matchId: string; onClose: () => void }) {
  const s = useSettings();
  const followed = isFollowed(s, matchId);
  const [theme, setTheme] = useState<ThemeChoice>("system");
  const [notifyNote, setNotifyNote] = useState<string | null>(null);
  const closeButton = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    setTheme(readTheme());
    closeButton.current?.focus();
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);

  const pickTheme = (choice: ThemeChoice) => {
    applyTheme(choice);
    setTheme(choice);
  };

  const toggleNotify = async (on: boolean) => {
    if (!on) {
      s.setNotify(false);
      return;
    }
    const allowed = await askNotify();
    s.setNotify(allowed);
    setNotifyNote(allowed ? null : "The browser blocked notifications. Allow them in its site settings.");
  };

  return createPortal(
    <div className="fixed inset-0 z-50" data-testid="settings-layer">
      <div className="absolute inset-0 animate-fade-in bg-black/40" onClick={onClose} data-testid="settings-backdrop" />
      <section
        role="dialog"
        aria-modal="true"
        aria-labelledby="settings-title"
        className="absolute inset-x-0 bottom-0 flex max-h-[88dvh] animate-sheet-up flex-col rounded-t-xl border border-line bg-surface sm:inset-y-0 sm:right-0 sm:left-auto sm:max-h-none sm:w-[24rem] sm:animate-panel-in sm:rounded-none"
        data-testid="settings-sheet"
      >
        <div className="mx-auto mt-2 h-1 w-10 shrink-0 rounded-full bg-surface-3 sm:hidden" aria-hidden />
        <button
          ref={closeButton}
          type="button"
          onClick={onClose}
          aria-label="Close settings"
          className="absolute top-3 right-3 inline-flex size-8 items-center justify-center rounded-full text-faint hover:bg-surface-2 hover:text-text"
        >
          <CloseIcon width={16} height={16} />
        </button>
        <div className="space-y-6 overflow-y-auto px-5 pt-4 pb-8">
          <h2 id="settings-title" className="font-display text-[22px] leading-7 font-bold">
            Settings
          </h2>

          <Group title="This match">
            <Switch
              label="Follow this match"
              hint="Unfollowed matches never pop up or notify."
              checked={followed}
              onChange={(on) => s.setFollowed(matchId, on)}
            />
          </Group>

          <Group title="Field pop-up">
            <Segmented label="Show the pop-up for" options={MODES} value={s.popupMode} onChange={s.setPopupMode} disabled={!followed} />
          </Group>

          <Group title="Alerts on the pop-up" hint="Switched-off alerts get no badge, and do not count as alert balls.">
            {ALERT_TYPES.map((a) => (
              <Switch
                key={a.type}
                label={a.label}
                checked={s.alertTypes[a.type]}
                onChange={(on) => s.setAlertType(a.type, on)}
                disabled={!followed}
              />
            ))}
          </Group>

          <Group title="Notifications">
            <Switch
              label="Desktop notifications"
              hint={canNotify() ? "For alert balls, only while this tab is hidden." : "This browser does not support notifications."}
              checked={s.notify}
              onChange={(on) => void toggleNotify(on)}
              disabled={!followed || !canNotify()}
            />
            {notifyNote && (
              <p className="text-xs text-wicket" role="alert">
                {notifyNote}
              </p>
            )}
          </Group>

          <Group title="Display">
            <Segmented label="Theme" options={THEMES} value={theme} onChange={pickTheme} />
            <label className="flex items-center justify-between gap-3 text-sm">
              <span className="font-semibold">Time zone on Info</span>
              <select
                value={s.timeZone}
                onChange={(e) => s.setTimeZone(e.target.value)}
                className="rounded-lg border border-line bg-surface-2 px-2 py-1.5 text-sm"
              >
                {TIME_ZONES.map((z) => (
                  <option key={z.id} value={z.id}>
                    {z.label}
                  </option>
                ))}
              </select>
            </label>
          </Group>
        </div>
      </section>
    </div>,
    document.body,
  );
}

function Group({ title, hint, children }: { title: string; hint?: string; children: React.ReactNode }) {
  return (
    <section className="space-y-2.5">
      <div>
        <h3 className="text-xs font-semibold tracking-wide text-muted uppercase">{title}</h3>
        {hint && <p className="text-xs text-faint">{hint}</p>}
      </div>
      {children}
    </section>
  );
}

function Switch({
  label,
  hint,
  checked,
  onChange,
  disabled = false,
}: {
  label: string;
  hint?: string;
  checked: boolean;
  onChange: (on: boolean) => void;
  disabled?: boolean;
}) {
  return (
    <label className={cn("flex items-center justify-between gap-3", disabled && "opacity-50")}>
      <span className="min-w-0">
        <span className="block text-sm font-semibold">{label}</span>
        {hint && <span className="block text-xs text-muted">{hint}</span>}
      </span>
      <button
        type="button"
        role="switch"
        aria-checked={checked}
        aria-label={label}
        disabled={disabled}
        onClick={() => onChange(!checked)}
        className={cn(
          "relative h-6 w-10 shrink-0 rounded-full transition",
          checked ? "bg-brand" : "bg-surface-3",
          !disabled && "cursor-pointer",
        )}
      >
        <span
          aria-hidden
          className={cn("absolute top-0.5 size-5 rounded-full bg-white shadow transition-all", checked ? "left-[1.125rem]" : "left-0.5")}
        />
      </button>
    </label>
  );
}

function Segmented<T extends string>({
  label,
  options,
  value,
  onChange,
  disabled = false,
}: {
  label: string;
  options: { id: T; label: string }[];
  value: T;
  onChange: (v: T) => void;
  disabled?: boolean;
}) {
  return (
    <div className={cn(disabled && "opacity-50")}>
      <p className="mb-1.5 text-sm font-semibold">{label}</p>
      <div className="flex rounded-xl bg-surface-2 p-1" role="radiogroup" aria-label={label}>
        {options.map((o) => (
          <button
            key={o.id}
            type="button"
            role="radio"
            aria-checked={value === o.id}
            disabled={disabled}
            onClick={() => onChange(o.id)}
            className={cn(
              "flex-1 rounded-lg px-2 py-1.5 text-xs font-semibold transition",
              value === o.id ? "bg-surface text-text shadow-card" : "text-muted hover:text-text",
            )}
          >
            {o.label}
          </button>
        ))}
      </div>
    </div>
  );
}
