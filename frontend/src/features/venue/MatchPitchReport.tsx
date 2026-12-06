import type { PitchReport } from "@/entities";
import { formatStart } from "@/shared/lib/format";
import { TeamMark } from "@/shared/ui/TeamMark";

export function MatchPitchReport({ report }: { report: PitchReport | null }) {
  return (
    <section aria-labelledby="pitch-report-heading" className="rounded-xl border border-line bg-surface p-4 sm:p-5">
      <h2 id="pitch-report-heading" className="font-display text-[22px] leading-7 font-bold">Match pitch report</h2>
      {report && <PitchReportDetails report={report} />}
    </section>
  );
}

function PitchReportDetails({ report }: { report: PitchReport }) {
  const observations: { key: string; label: string; value: string | number | null }[] = [
    { key: "number", label: "Pitch number", value: report.number },
    { key: "soil", label: "Soil", value: report.soil },
    { key: "appearance", label: "Appearance", value: report.appearance },
    { key: "grass_cover", label: "Grass cover", value: report.grass_cover },
    { key: "moisture", label: "Surface moisture", value: report.moisture },
    { key: "expected_pace", label: "Expected pace", value: report.expected_pace },
    { key: "expected_spin", label: "Expected spin", value: report.expected_spin },
  ];

  return (
    <>
      <p className="mt-1 text-sm text-muted">
        {report.reporters} · Pre-match ·{" "}
        <time dateTime={report.reported_at}>{formatStart(report.reported_at, true, "en-GB", "Asia/Kolkata")} IST</time>
      </p>
      <div className="mt-4 grid items-start gap-5 lg:grid-cols-2 lg:gap-6">
        <div>
          <dl className="divide-y divide-line border-y border-line">
            {observations.map(({ key, label, value }) => (
              <div key={key} className="grid grid-cols-[7rem_minmax(0,1fr)] gap-2 py-2 text-sm sm:grid-cols-[8rem_minmax(0,1fr)]">
                <dt className="text-muted">{label}</dt>
                <dd className="font-medium">{value ?? "—"}</dd>
              </div>
            ))}
          </dl>
          <blockquote className="mt-4 border-l-2 border-brand pl-3 text-sm">“{report.quote}”</blockquote>
        </div>
        <div className="min-w-0 border-t border-line pt-3 lg:border-t-0 lg:border-l lg:pt-0 lg:pl-6">
          <h3 className="font-display text-xl font-bold">What it meant for each team</h3>
          <ul className="mt-2 divide-y divide-line">
            {report.team_notes.map(({ team, role, text }) => (
              <li key={team.id} className="flex items-start gap-3 py-3">
                <TeamMark team={team} size="sm" />
                <div className="min-w-0">
                  <p className="text-sm font-semibold">{team.name}</p>
                  <p className="mt-0.5 text-xs font-medium text-brand">{role === "batting_first" ? "Batting first" : "Chasing"}</p>
                  <p className="mt-1 text-sm text-muted">{text}</p>
                </div>
              </li>
            ))}
          </ul>
        </div>
      </div>
    </>
  );
}
