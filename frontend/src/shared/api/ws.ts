import type { WsMessage } from "@/entities";
import { SOCKET, wsUrl } from "@/shared/lib/config";

export type ConnectionState = "connecting" | "open" | "reconnecting" | "closed";

export interface SocketHandlers {
  onMessage: (message: WsMessage) => void;
  onState: (state: ConnectionState) => void;
}

export interface SocketOptions {
  url?: string;
  createSocket?: (url: string) => WebSocket;
  backoffBaseMs?: number;
  backoffMaxMs?: number;
  staleAfterMs?: number;
}

/** Exponential backoff: base, 2x base, 4x base ... capped at max. */
export function backoffDelay(attempt: number, baseMs: number, maxMs: number): number {
  return Math.min(baseMs * 2 ** Math.max(attempt, 0), maxMs);
}

/**
 * A match WebSocket that reconnects with exponential backoff and treats a silent
 * connection (no message or heartbeat within `staleAfterMs`) as dropped.
 */
export function connectMatchSocket(
  matchId: string,
  handlers: SocketHandlers,
  options: SocketOptions = {},
): { close: () => void } {
  const url = options.url ?? wsUrl(`/ws/matches/${encodeURIComponent(matchId)}`);
  const create = options.createSocket ?? ((u: string) => new WebSocket(u));
  const base = options.backoffBaseMs ?? SOCKET.backoffBaseMs;
  const max = options.backoffMaxMs ?? SOCKET.backoffMaxMs;
  const staleAfter = options.staleAfterMs ?? SOCKET.staleAfterMs;

  let socket: WebSocket | null = null;
  let attempt = 0;
  let closedByUser = false;
  let retryTimer: ReturnType<typeof setTimeout> | null = null;
  let staleTimer: ReturnType<typeof setTimeout> | null = null;

  const clearStale = () => {
    if (staleTimer) clearTimeout(staleTimer);
    staleTimer = null;
  };
  const armStale = () => {
    clearStale();
    staleTimer = setTimeout(() => socket?.close(), staleAfter);
  };

  const open = () => {
    handlers.onState(attempt === 0 ? "connecting" : "reconnecting");
    const ws = create(url);
    socket = ws;
    ws.onopen = () => {
      attempt = 0;
      handlers.onState("open");
      armStale();
    };
    ws.onmessage = (event: MessageEvent) => {
      armStale();
      try {
        handlers.onMessage(JSON.parse(String(event.data)) as WsMessage);
      } catch {
        /* ignore malformed frames */
      }
    };
    ws.onclose = () => {
      clearStale();
      if (socket !== ws) return;
      socket = null;
      if (closedByUser) {
        handlers.onState("closed");
        return;
      }
      handlers.onState("reconnecting");
      retryTimer = setTimeout(open, backoffDelay(attempt++, base, max));
    };
    ws.onerror = () => ws.close();
  };

  open();

  return {
    close: () => {
      closedByUser = true;
      if (retryTimer) clearTimeout(retryTimer);
      clearStale();
      const ws = socket;
      socket = null;
      ws?.close();
      handlers.onState("closed");
    },
  };
}
