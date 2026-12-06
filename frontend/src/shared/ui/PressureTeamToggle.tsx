import type { Team } from "@/entities";
import { teamColors } from "@/shared/lib/teamColors";

/** Single toggle button switching the Pressure Index perspective between the two teams. */
export function PressureTeamToggle({
  teams,
  active,
  onToggle,
}: {
  teams: readonly [Team, Team];
  active: Team;
  onToggle: (nextTeamId: string) => void;
}) {
  const other = active.id === teams[0].id ? teams[1] : teams[0];
  const color = teamColors(active).primary;
  return (
    <button
      type="button"
      onClick={() => onToggle(other.id)}
      data-testid="pressure-team-toggle"
      aria-label={`Pressure on ${active.short_name}. Switch to ${other.short_name}`}
      aria-pressed={active.id !== teams[0].id}
      className="mt-1 inline-flex items-center gap-1.5 rounded-full border border-line bg-surface-2 px-2 py-0.5 text-[10px] font-bold text-text transition hover:border-brand hover:bg-surface focus-visible:ring-2 focus-visible:ring-brand focus-visible:outline-none"
    >
      <span className="size-1.5 shrink-0 rounded-full" style={{ background: color }} aria-hidden />
      <span>On {active.short_name}</span>
      <span aria-hidden className="text-faint">
        ⇄
      </span>
    </button>
  );
}
