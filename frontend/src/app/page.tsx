import { MatchList } from "@/features/match-list";

export default function HomePage() {
  return (
    <main className="mx-auto max-w-6xl px-4 pt-8 pb-16 sm:px-6">
      <div className="mb-6">
        <h1 className="font-display text-[28px] leading-8 font-bold tracking-tight">Match Companion</h1>
        <p className="mt-1 max-w-prose text-sm text-pretty text-muted">
          Replay the IPL 2026 Final ball by ball and explore pressure, win chance and shot placement.
        </p>
      </div>
      <MatchList />
    </main>
  );
}
