import type { Team } from "@/entities";
import { cn } from "@/shared/lib/cn";
import { teamColors, teamGradient } from "@/shared/lib/teamColors";

/** Monogram badge in the team's jersey colours (ADR 0007). */
export function TeamMark({ team, size = "md" }: { team: Team; size?: "sm" | "md" | "lg" }) {
  const colors = teamColors(team);
  return (
    <span
      aria-hidden
      className={cn(
        "inline-flex shrink-0 items-center justify-center rounded-full border font-display font-bold tracking-tight text-white",
        size === "sm" && "size-7 text-[10px]",
        size === "md" && "size-10 text-xs",
        size === "lg" && "size-12 text-sm",
      )}
      style={{
        background: teamGradient(team),
        borderColor: team.short_name === "RCB" ? colors.primary : colors.secondary,
        textShadow: "0 1px 2px rgb(0 0 0 / 0.45)",
      }}
    >
      {team.short_name}
    </span>
  );
}
