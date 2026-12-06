import { useEffect } from "react";

import { ApiError, api, type RestClient } from "@/shared/api/rest";
import { connectMatchSocket, type SocketOptions } from "@/shared/api/ws";
import { DERIVED_REFRESH_MS } from "@/shared/lib/config";

import { useMatchStore } from "./matchStore";

type StoreApi = typeof useMatchStore;

export interface SessionDeps {
  client?: RestClient;
  store?: StoreApi;
  socket?: SocketOptions;
  refreshMs?: number;
}

/**
 * Live session for one match: WebSocket -> store, REST resync on `seq` gaps, and
 * throttled refresh of the scorecard and chart read models whenever `lastSeq` moves.
 */
export function startMatchSession(matchId: string, deps: SessionDeps = {}): () => void {
  const client = deps.client ?? api;
  const store = deps.store ?? useMatchStore;
  const refreshMs = deps.refreshMs ?? DERIVED_REFRESH_MS;
  let stopped = false;
  let resyncing = false;
  let refreshTimer: ReturnType<typeof setTimeout> | null = null;
  let refreshedSeq = -1;

  store.getState().start(matchId);

  const report = (error: unknown) => {
    if (stopped) return;
    store.getState().setError(error instanceof ApiError ? error.message : "Something went wrong.");
  };

  // Single-flight: one fetch at a time, in order; if balls arrived meanwhile, fetch again.
  let refreshing = false;
  const refreshDerived = async () => {
    refreshTimer = null;
    if (refreshing) return;
    refreshing = true;
    try {
      while (!stopped && store.getState().lastSeq !== refreshedSeq) {
        const seq = store.getState().lastSeq;
        const [scorecard, charts] = await Promise.all([
          client.getScorecard(matchId),
          client.getCharts(matchId),
        ]);
        refreshedSeq = seq;
        if (!stopped) store.getState().setDerived({ scorecard, charts });
      }
    } catch (error) {
      report(error);
    } finally {
      refreshing = false;
    }
  };

  const resync = async () => {
    if (resyncing) return;
    resyncing = true;
    try {
      const since = store.getState().lastSeq;
      const [missed, detail] = await Promise.all([
        client.getBalls(matchId, since),
        client.getMatch(matchId),
      ]);
      if (!stopped) store.getState().resync(missed, detail);
    } catch (error) {
      report(error);
    } finally {
      resyncing = false;
    }
  };

  const unsubscribe = store.subscribe((state, previous) => {
    if (state.needsResync && !previous.needsResync) void resync();
    if (state.lastSeq !== previous.lastSeq || (state.detail && !previous.detail)) {
      if (!refreshTimer) refreshTimer = setTimeout(() => void refreshDerived(), refreshMs);
    }
  });

  const socket = connectMatchSocket(
    matchId,
    {
      onMessage: (msg) => store.getState().receive(msg),
      onState: (state) => {
        if (!stopped) store.getState().setConnection(state);
      },
    },
    deps.socket,
  );

  return () => {
    stopped = true;
    unsubscribe();
    if (refreshTimer) clearTimeout(refreshTimer);
    socket.close();
  };
}

/** React binding: keeps one live session open while the match pages are mounted. */
export function useMatchSession(matchId: string): void {
  useEffect(() => startMatchSession(matchId), [matchId]);
}
