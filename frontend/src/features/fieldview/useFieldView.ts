import { useEffect, useRef, useState } from "react";

import type { FieldView } from "@/entities";
import { ApiError, api, type FieldViewQuery, type RestClient } from "@/shared/api/rest";
import { DERIVED_REFRESH_MS } from "@/shared/lib/config";
import { useMatchStore } from "@/stores/matchStore";

export interface FieldViewState {
  data: FieldView | null;
  error: string | null;
  loading: boolean;
}

/** Fetches the Field View for the filters and refetches as live balls arrive. */
export function useFieldView(
  matchId: string,
  query: FieldViewQuery,
  client: RestClient = api,
  refreshMs: number = DERIVED_REFRESH_MS,
): FieldViewState {
  const lastSeq = useMatchStore((s) => s.lastSeq);
  const [state, setState] = useState<FieldViewState>({ data: null, error: null, loading: true });
  const key = JSON.stringify(query);
  const latest = useRef(0);
  const shownKey = useRef<string | null>(null);

  useEffect(() => {
    const request = ++latest.current;
    // New filters load at once; live updates for the same filters are throttled.
    const delay = shownKey.current === key ? refreshMs : 0;
    const timer = setTimeout(async () => {
      try {
        const data = await client.getFieldView(matchId, JSON.parse(key) as FieldViewQuery);
        if (request !== latest.current) return;
        shownKey.current = key;
        setState({ data, error: null, loading: false });
      } catch (error) {
        if (request !== latest.current) return;
        const message = error instanceof ApiError ? error.message : "Something went wrong.";
        setState((s) => ({ ...s, error: message, loading: false }));
      }
    }, delay);
    return () => clearTimeout(timer);
  }, [matchId, key, lastSeq, client, refreshMs]);

  return state;
}
