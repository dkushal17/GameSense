"use client";

import type { RestClient } from "@/shared/api/rest";
import { Card, CardHeader } from "@/shared/ui/Card";

import { BallExplanations } from "./DecisionSheet";
import { useDecisions } from "./useDecisions";

/** Field: why the highlighted ball's decisions may have made sense (A1, PA.21). */
export function BallDecisionsCard({ matchId, ball, client }: { matchId: string; ball: number; client?: RestClient }) {
  const { data } = useDecisions(matchId, ball, client);
  if (!data || data.decisions.length === 0) return null;
  return (
    <Card className="mt-4" data-testid="ball-decisions">
      <CardHeader title="Why this ball" />
      <div className="px-4 pb-4">
        <BallExplanations data={data} matchId={matchId} onField />
      </div>
    </Card>
  );
}
