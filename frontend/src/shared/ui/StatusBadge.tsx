import type { MatchStatus } from "@/entities";
import { cn } from "@/shared/lib/cn";

const styles: Record<MatchStatus, string> = {
  live: "bg-wicket/12 text-wicket",
  innings_break: "bg-extra/12 text-extra",
  upcoming: "bg-brand-2/12 text-brand-2",
  completed: "bg-surface-3 text-muted",
};

const labels: Record<MatchStatus, string> = {
  live: "Live",
  innings_break: "Innings break",
  upcoming: "Upcoming",
  completed: "Result",
};

export function StatusBadge({ status, replay = false }: { status: MatchStatus; replay?: boolean }) {
  return (
    <span
      className={cn(
        "inline-flex shrink-0 items-center gap-1.5 rounded px-2 py-1 text-[11px] font-bold tracking-wide",
        styles[status],
      )}
    >
      {status === "live" && (
        <span className="relative flex size-2">
          <span className="absolute inline-flex size-full animate-ping rounded-full bg-wicket opacity-60" />
          <span className="relative inline-flex size-2 rounded-full bg-wicket" />
        </span>
      )}
      {labels[status]}{replay && status === "live" ? " · Replay" : ""}
    </span>
  );
}
