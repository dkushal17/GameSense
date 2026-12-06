import { cn } from "@/shared/lib/cn";

/** A player's name that opens their Player Card (B10). */
export function PlayerName({
  name,
  onOpen,
  className,
  children,
}: {
  name: string;
  onOpen: () => void;
  className?: string;
  children?: React.ReactNode;
}) {
  return (
    <button
      type="button"
      onClick={onOpen}
      aria-label={`Player card: ${name}`}
      className={cn(
        "max-w-full cursor-pointer truncate text-left underline-offset-2 hover:underline focus-visible:underline",
        className,
      )}
      data-testid="player-name"
    >
      {children ?? name}
    </button>
  );
}
