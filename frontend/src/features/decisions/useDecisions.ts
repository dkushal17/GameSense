"use client";

import { useEffect, useRef, useState } from "react";

import type { Decisions } from "@/entities";
import { ApiError, api, type RestClient } from "@/shared/api/rest";
import { DERIVED_REFRESH_MS } from "@/shared/lib/config";
import { useMatchStore } from "@/stores/matchStore";

interface State {
  data: Decisions | null;
  error: string | null;
}

/**
 * Decisions from the balls replayed so far, refreshed as balls arrive (and after a
 * rewind, which removes later ones). With `ball`, also that ball's full explanations;
 * without `withIndex`, omits the brief list of every decision.
 */
export function useDecisions(
  matchId: string,
  ball: number | null = null,
  client: RestClient = api,
  refreshMs: number = DERIVED_REFRESH_MS,
  withIndex = true,
): State {
  // Any change in what has been replayed (a new ball, a rewind or a reset) refreshes;
  // a reset's snapshot need not change `lastSeq`, so the ball count and replay position count too.
  const replayed = useMatchStore((s) => `${s.lastSeq}:${s.balls.length}:${s.replay?.position ?? ""}`);
  const [state, setState] = useState<State>({ data: null, error: null });
  const loadedFor = useRef<number | null | undefined>(undefined);

  useEffect(() => {
    let current = true;
    const timer = setTimeout(
      async () => {
        try {
          const data = await client.getDecisions(matchId, {
            ...(ball === null ? {} : { ball }),
            ...(withIndex ? {} : { index: false }),
          });
          if (!current) return;
          loadedFor.current = ball;
          setState({ data, error: null });
        } catch (error) {
          if (!current) return;
          setState((s) => ({ ...s, error: error instanceof ApiError ? error.message : "Something went wrong." }));
        }
      },
      loadedFor.current === ball ? refreshMs : 0,
    );
    return () => {
      current = false;
      clearTimeout(timer);
    };
  }, [matchId, ball, replayed, client, refreshMs, withIndex]);

  return state;
}
