import type {
  Balls,
  Charts,
  Decisions,
  DewImpact,
  FieldView,
  InningsReport,
  MatchDetail,
  MatchSummary,
  PlayerCard,
  Pressure,
  ReplayCommand,
  ReplayStatus,
  Scorecard,
  Venue,
} from "@/entities";
import { API_URL } from "@/shared/lib/config";

export class ApiError extends Error {
  constructor(
    readonly status: number,
    message: string,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

type Fetcher = typeof fetch;

export function createRestClient(baseUrl: string = API_URL, fetcher: Fetcher = (...a) => fetch(...a)) {
  async function request<T>(path: string, init?: RequestInit): Promise<T> {
    let response: Response;
    try {
      response = await fetcher(`${baseUrl}${path}`, {
        ...init,
        headers: { "Content-Type": "application/json", ...init?.headers },
        cache: "no-store",
      });
    } catch {
      throw new ApiError(0, "Can't reach the match server. Is the backend running on port 8000?");
    }
    if (!response.ok) {
      const body = (await response.json().catch(() => null)) as { detail?: unknown } | null;
      const detail = typeof body?.detail === "string" ? body.detail : response.statusText;
      throw new ApiError(response.status, detail || `Request failed (${response.status})`);
    }
    return (await response.json()) as T;
  }

  const match = (id: string) => `/api/v1/matches/${encodeURIComponent(id)}`;

  return {
    getMatches: () => request<MatchSummary[]>("/api/v1/matches"),
    getMatch: (id: string) => request<MatchDetail>(match(id)),
    getPressure: (id: string) => request<Pressure>(`${match(id)}/pressure`),
    getDecisions: (id: string, query: { ball?: number; seq?: number; index?: boolean } = {}) =>
      request<Decisions>(`${match(id)}/decisions${queryString(query)}`),
    getVenue: (id: string) => request<Venue>(`${match(id)}/venue`),
    getDewImpact: (id: string, seq?: number) => request<DewImpact>(`${match(id)}/dew${queryString({ seq })}`),
    getReport: (id: string, innings?: number) => request<InningsReport>(`${match(id)}/report${queryString({ innings })}`),
    getPlayerCard: (playerId: string, matchId: string) =>
      request<PlayerCard>(`/api/v1/players/${encodeURIComponent(playerId)}${queryString({ match_id: matchId })}`),
    getScorecard: (id: string) => request<Scorecard>(`${match(id)}/scorecard`),
    getCharts: (id: string) => request<Charts>(`${match(id)}/charts`),
    getBalls: (id: string, sinceSeq = 0) => request<Balls>(`${match(id)}/balls?since_seq=${sinceSeq}`),
    getFieldView: (id: string, query: FieldViewQuery = {}) =>
      request<FieldView>(`${match(id)}/fieldview${queryString(query)}`),
    getReplay: (id: string) => request<ReplayStatus>(`${match(id)}/replay`),
    sendReplay: (id: string, command: ReplayCommand) =>
      request<ReplayStatus>(`${match(id)}/replay`, { method: "POST", body: JSON.stringify(command) }),
  };
}

/** Field View filters (B7); omitted values are not sent. */
export interface FieldViewQuery {
  innings?: number;
  batter?: string;
  bowler?: string;
  phase?: string;
  outcome?: string;
  from_over?: number;
  to_over?: number;
}

export function queryString(params: object): string {
  const pairs = Object.entries(params).filter(([, v]) => v !== undefined && v !== null && v !== "");
  return pairs.length ? `?${new URLSearchParams(pairs.map(([k, v]) => [k, String(v)])).toString()}` : "";
}

export type RestClient = ReturnType<typeof createRestClient>;

export const api: RestClient = createRestClient();
