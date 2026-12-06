"use client";

import { useState } from "react";

import type { ReplayAction } from "@/entities";
import { ApiError, api } from "@/shared/api/rest";
import { cn } from "@/shared/lib/cn";
import { REPLAY_SPEEDS } from "@/shared/lib/config";
import { FinishIcon, PauseIcon, PlayIcon, RestartIcon, StepIcon } from "@/shared/ui/icons";
import { useMatchStore } from "@/stores/matchStore";

/** Fixed transport for the ball-by-ball replay. */
export function ReplayBar({ matchId }: { matchId: string }) {
  const replay = useMatchStore((s) => s.replay);
  const setReplay = useMatchStore((s) => s.setReplay);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  if (!replay) return null;

  const send = async (action: ReplayAction, speed?: number) => {
    setBusy(true);
    try {
      setReplay(await api.sendReplay(matchId, { action, speed: speed ?? null }));
      setError(null);
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Replay command failed");
    } finally {
      setBusy(false);
    }
  };

  const playing = replay.state === "playing";
  const finished = replay.state === "finished";
  const progress = replay.total ? (replay.position / replay.total) * 100 : 0;

  return (
    <div className="fixed inset-x-0 bottom-0 z-40 border-t border-line bg-surface pb-[env(safe-area-inset-bottom)]">
      <div
        role="region"
        aria-label="Replay controls"
        className="mx-auto max-w-7xl"
      >
        <div
          className="h-1 bg-surface-3"
          role="progressbar"
          aria-label="Replay progress"
          aria-valuemin={0}
          aria-valuemax={replay.total}
          aria-valuenow={replay.position}
        >
          <div
            className="h-full bg-brand transition-[width] duration-[280ms]"
            style={{ width: `${progress}%` }}
          />
        </div>

        <div className="grid grid-cols-[1fr_auto_1fr] items-center gap-1.5 px-3 py-2 sm:gap-4 sm:px-6">
          <div className="min-w-0">
            <p className="text-[10px] leading-tight font-semibold text-muted sm:text-xs">Match replay</p>
            <p className="tabular mt-0.5 font-mono text-[10px] leading-tight font-medium sm:text-xs" data-testid="replay-position">
              {finished ? "Replay complete" : `Ball ${replay.position} / ${replay.total}`}
            </p>
          </div>
          <div className="flex items-center gap-1.5 sm:gap-2">
            <button
              type="button"
              onClick={() => send(playing ? "pause" : "play")}
              disabled={busy || finished}
              aria-label={playing ? "Pause replay" : "Play replay"}
              className="inline-flex size-9 shrink-0 items-center justify-center rounded-lg bg-brand text-on-brand transition hover:brightness-110 focus-visible:ring-2 focus-visible:ring-brand focus-visible:ring-offset-2 focus-visible:ring-offset-surface focus-visible:outline-none disabled:opacity-40 sm:size-10"
            >
              {playing ? <PauseIcon /> : <PlayIcon />}
            </button>
            <ControlButton label="Next ball" onClick={() => send("step")} disabled={busy || playing || finished}>
              <StepIcon width={17} height={17} />
            </ControlButton>
            <ControlButton label="Jump to end of match" onClick={() => send("finish")} disabled={busy || finished}>
              <FinishIcon width={17} height={17} />
            </ControlButton>
            <ControlButton label="Restart replay" onClick={() => send("reset")} disabled={busy}>
              <RestartIcon width={17} height={17} />
            </ControlButton>
          </div>
          <div className="ml-auto min-w-0">
            <label className="flex items-center justify-end gap-2 text-xs text-muted">
              <span className="sr-only sm:not-sr-only">Replay speed</span>
              <select
                value={replay.speed}
                onChange={(e) => send("speed", Number(e.target.value))}
                disabled={busy}
                className="h-8 cursor-pointer rounded-lg border border-line bg-surface px-1 text-xs font-semibold text-text focus-visible:ring-2 focus-visible:ring-brand focus-visible:outline-none sm:px-2"
              >
                {REPLAY_SPEEDS.map((s) => (
                  <option key={s} value={s}>
                    {s}×
                  </option>
                ))}
              </select>
            </label>
          </div>
        </div>
        {error && (
          <p role="alert" className="border-t border-line px-3 py-1.5 text-xs text-wicket">
            {error}
          </p>
        )}
      </div>
    </div>
  );
}

function ControlButton({
  label,
  onClick,
  disabled,
  children,
}: {
  label: string;
  onClick: () => void;
  disabled?: boolean;
  children: React.ReactNode;
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      disabled={disabled}
      aria-label={label}
      title={label}
      className={cn(
        "inline-flex size-8 shrink-0 items-center justify-center rounded-lg border border-line text-muted transition sm:size-9",
        "hover:bg-surface-2 hover:text-text focus-visible:ring-2 focus-visible:ring-brand focus-visible:outline-none",
        "disabled:opacity-30 disabled:hover:bg-transparent",
      )}
    >
      {children}
    </button>
  );
}
