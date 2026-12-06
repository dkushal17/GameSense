"use client";

import { useMatchStore } from "@/stores/matchStore";
import { useMatchSession } from "@/stores/matchSession";

/** Opens the live connection for the match and shows connection problems. */
export function LiveSession({ matchId }: { matchId: string }) {
  useMatchSession(matchId);
  const connection = useMatchStore((s) => s.connection);
  const error = useMatchStore((s) => s.error);
  const hasData = useMatchStore((s) => s.detail !== null);

  if (connection === "reconnecting" || (error && !hasData)) {
    return (
      <div
        role="status"
        className="mx-auto mb-2 flex max-w-3xl items-center gap-2 px-4 text-xs font-medium text-extra"
      >
        <span className="size-2 animate-pulse rounded-full bg-extra" />
        {connection === "reconnecting"
          ? "Connection lost — reconnecting and catching up on missed balls…"
          : error}
      </div>
    );
  }
  return null;
}
