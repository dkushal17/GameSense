import { cn } from "@/shared/lib/cn";
import { chipTone, type ChipTone } from "@/shared/lib/format";

const tones: Record<ChipTone, string> = {
  dot: "border border-line bg-surface text-muted",
  run: "border border-line bg-surface-2 text-text",
  four: "bg-four/13 text-brand",
  six: "bg-six/14 text-six",
  wicket: "bg-wicket/12 text-wicket",
  extra: "bg-extra/15 text-extra ring-1 ring-extra/40 ring-inset",
};

const labels: Record<ChipTone, string> = {
  dot: "dot ball",
  run: "runs",
  four: "four",
  six: "six",
  wicket: "wicket",
  extra: "extra",
};

export function BallChip({
  chip,
  size = "md",
  animate = false,
}: {
  chip: string;
  size?: "sm" | "md";
  animate?: boolean;
}) {
  const tone = chipTone(chip);
  return (
    <span
      data-tone={tone}
      aria-label={`${chip === "•" ? "0" : chip} (${labels[tone]})`}
      className={cn(
        "tabular inline-flex shrink-0 items-center justify-center rounded font-bold",
        size === "md" ? "h-8 min-w-8 px-1.5 text-[13px]" : "h-6 min-w-6 px-1 text-[11px]",
        tones[tone],
        animate && "animate-pop-in",
      )}
    >
      {chip}
    </span>
  );
}
