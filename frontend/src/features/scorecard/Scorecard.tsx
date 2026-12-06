"use client";

import type { InningsScorecard } from "@/entities";
import { cn } from "@/shared/lib/cn";
import { Card, CardHeader } from "@/shared/ui/Card";
import { InningsSwitch } from "@/shared/ui/InningsSwitch";
import { PlayerName } from "@/shared/ui/PlayerName";
import { Skeleton } from "@/shared/ui/Skeleton";
import { StateMessage } from "@/shared/ui/StateMessage";
import { pickInnings, useMatchStore } from "@/stores/matchStore";
import { usePlayerCard } from "@/stores/playerCardStore";

/** Full scorecard for the selected innings (B4). */
export function Scorecard({ partnerships }: { partnerships?: React.ReactNode }) {
  const scorecard = useMatchStore((s) => s.scorecard);
  const selected = useMatchStore((s) => s.selectedInnings);
  const select = useMatchStore((s) => s.selectInnings);

  if (!scorecard) {
    return (
      <div className="space-y-3" aria-busy="true">
        <Skeleton className="h-16 w-full rounded-2xl" />
        <Skeleton className="h-72 w-full rounded-2xl" />
      </div>
    );
  }
  const innings = pickInnings(scorecard.innings, selected);
  if (!innings) {
    return <StateMessage title="No scorecard yet" body="The scorecard fills in from the first ball." />;
  }
  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <h1 className="font-display text-[28px] leading-8 font-bold">Innings scorecard</h1>
        <InningsSwitch
          value={innings.innings_no}
          onChange={select}
          options={scorecard.innings.map((i) => ({
            innings_no: i.innings_no,
            label: i.batting_team.name,
            score: `${i.runs}/${i.wickets} (${i.overs})`,
          }))}
        />
      </div>
      <InningsScorecardView innings={innings} partnerships={innings.partnerships.length > 0 ? partnerships : undefined} />
    </div>
  );
}

const num = "tabular px-2 py-2.5 text-right whitespace-nowrap";
const head = "px-2 py-2 text-[11px] font-semibold tracking-wide text-muted";
const panel = "min-w-0 overflow-hidden rounded-xl shadow-none";
const title = "[&_h2]:font-display [&_h2]:text-[22px] [&_h2]:leading-7 [&_h2]:font-bold [&_h2]:normal-case [&_h2]:text-text";
const tableScroll = "overflow-x-auto focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-brand";

export function InningsScorecardView({ innings, partnerships }: { innings: InningsScorecard; partnerships?: React.ReactNode }) {
  const e = innings.extras;
  return (
    <div className="space-y-6">
      <Card className={panel}>
        <CardHeader title={`${innings.batting_team.name} batting`} className={title} />
        <div className={tableScroll} role="region" aria-label="Scrollable batting figures" tabIndex={0}>
          <table className="w-full min-w-[340px] text-sm" aria-label="Batting">
            <thead>
              <tr className="border-y border-line bg-surface-2">
                <th scope="col" className={cn(head, "sticky left-0 bg-surface-2 pl-4 text-left")}>Batter</th>
                <th scope="col" className={cn(head, "text-right")}>R</th>
                <th scope="col" className={cn(head, "text-right")}>B</th>
                <th scope="col" className={cn(head, "text-right")}>4s</th>
                <th scope="col" className={cn(head, "text-right")}>6s</th>
                <th scope="col" className={cn(head, "pr-4 text-right")}>SR</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-line">
              {innings.batting.map((b) => (
                <tr key={b.id} data-testid="batting-row" className={cn(!b.is_out && "bg-brand-soft")}>
                  <td className={cn("sticky left-0 max-w-40 py-2.5 pr-2 pl-4 sm:max-w-none", b.is_out ? "bg-surface" : "bg-brand-soft")}>
                    <PlayerName
                      name={b.name}
                      onOpen={() => usePlayerCard.getState().open(b.id)}
                      className={cn("block font-semibold", !b.is_out && "text-brand")}
                    />
                    <p className="text-xs text-muted">{b.dismissal}</p>
                  </td>
                  <td className={cn(num, "font-black")}>{b.runs}</td>
                  <td className={cn(num, "text-muted")}>{b.balls}</td>
                  <td className={cn(num, "text-muted")}>{b.fours}</td>
                  <td className={cn(num, "text-muted")}>{b.sixes}</td>
                  <td className={cn(num, "pr-4 text-muted")}>{b.strike_rate}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <div className="space-y-1.5 border-t border-line px-4 py-3 text-sm">
          <p className="flex justify-between gap-3" data-testid="extras">
            <span className="font-semibold">Extras</span>
            <span className="tabular text-muted">
              <span className="font-bold text-text">{e.total}</span> (b {e.byes}, lb {e.legbyes}, w {e.wides}, nb{" "}
              {e.noballs}, p {e.penalty})
            </span>
          </p>
          <p className="flex items-baseline justify-between gap-3 border-t border-line pt-1.5 text-base" data-testid="total">
            <span className="font-black">Total</span>
            <span className="tabular">
              <span className="font-display text-[22px] font-bold">
                {innings.runs}/{innings.wickets}
              </span>{" "}
              <span className="text-sm text-muted">
                ({innings.overs} ov, RR {innings.run_rate})
              </span>
            </span>
          </p>
          {innings.yet_to_bat.length > 0 && (
            <p className="pt-1 text-xs text-muted" data-testid="yet-to-bat">
              <span className="font-semibold text-text">Yet to bat: </span>
              {innings.yet_to_bat.join(", ")}
            </p>
          )}
        </div>
      </Card>

      {innings.fall_of_wickets.length > 0 && (
        <Card className={panel}>
          <CardHeader title="Fall of wickets" className={title} />
          <ol className="flex flex-wrap gap-2 px-4 pb-4" data-testid="fall-of-wickets">
            {innings.fall_of_wickets.map((f) => (
              <li key={f.wicket_number} className="tabular rounded border-l-2 border-wicket bg-surface-2 px-2.5 py-1.5 text-xs">
                <span className="font-bold text-wicket">
                  {f.runs}-{f.wicket_number}
                </span>{" "}
                <span className="text-muted">
                  ({f.name}, {f.overs} ov)
                </span>
              </li>
            ))}
          </ol>
        </Card>
      )}

      <div className={cn("grid items-start gap-6", partnerships ? "lg:grid-cols-[minmax(0,7fr)_minmax(0,5fr)]" : undefined)}>
        <Card className={panel}>
          <CardHeader title={`${innings.bowling_team.name} bowling`} className={title} />
          <div className={tableScroll} role="region" aria-label="Scrollable bowling figures" tabIndex={0}>
            <table className="w-full min-w-[520px] text-sm" aria-label="Bowling">
              <thead>
                <tr className="border-y border-line bg-surface-2">
                  <th scope="col" className={cn(head, "sticky left-0 bg-surface-2 pl-4 text-left")}>Bowler</th>
                  {["O", "M", "R", "W", "Econ", "Dots", "Wd", "Nb"].map((h) => (
                    <th key={h} scope="col" className={cn(head, "text-right", h === "Nb" && "pr-4")}>
                      {h}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody className="divide-y divide-line">
                {innings.bowling.map((b) => (
                  <tr key={b.id} data-testid="bowling-row">
                    <td className="sticky left-0 bg-surface py-2.5 pr-2 pl-4 font-semibold">
                      <PlayerName name={b.name} onOpen={() => usePlayerCard.getState().open(b.id)} />
                    </td>
                    <td className={num}>{b.overs}</td>
                    <td className={cn(num, "text-muted")}>{b.maidens}</td>
                    <td className={num}>{b.runs}</td>
                    <td className={cn(num, "font-black", b.wickets > 0 && "text-wicket")}>{b.wickets}</td>
                    <td className={cn(num, "text-muted")}>{b.economy}</td>
                    <td className={cn(num, "text-muted")}>{b.dots}</td>
                    <td className={cn(num, "text-muted")}>{b.wides}</td>
                    <td className={cn(num, "pr-4 text-muted")}>{b.noballs}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
        {partnerships}
      </div>
    </div>
  );
}
