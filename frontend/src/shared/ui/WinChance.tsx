import type { WinNow } from "@/entities";
import { teamColors } from "@/shared/lib/teamColors";

export function WinChance({ win, label = "Formula estimate" }: { win: WinNow; label?: string }) {
  const first = Math.round(win.first_team_pct);
  const second = 100 - first;
  const firstColor = teamColors(win.first_team).primary;
  const secondColor = teamColors(win.second_team).primary;

  return (
    <div
      className="min-w-0 flex-1"
      role="img"
      title="Formula estimate from runs, balls and wickets"
      aria-label={`Win chance: ${win.first_team.short_name} ${first}%, ${win.second_team.short_name} ${second}%`}
    >
      <div className="tabular mb-1 flex flex-wrap items-center justify-between gap-x-2 text-xs font-semibold">
        <span data-testid="win-first">{win.first_team.short_name} {first}%</span>
        <span className="text-center text-[10px] font-medium text-muted">{label}</span>
        <span data-testid="win-second">{second}% {win.second_team.short_name}</span>
      </div>
      <div aria-hidden="true" className="flex h-1.5 overflow-hidden rounded-full bg-surface-3">
        <div
          className="transition-[width] duration-[280ms]"
          style={{
            width: `${first}%`,
            background: win.first_team.short_name === "GT" ? "var(--gt-series)" : firstColor,
          }}
          data-testid="win-bar-first"
        />
        <div className="flex-1" style={{ background: secondColor }} data-testid="win-bar-second" />
      </div>
    </div>
  );
}
