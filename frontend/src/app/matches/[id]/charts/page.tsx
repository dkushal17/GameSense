import { MatchCharts } from "@/features/charts";
import { PressurePanel } from "@/features/pressure";

export default async function ChartsPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  return (
    <div className="space-y-6">
      <h1 className="font-display text-[28px] leading-8 font-bold">Runs, pace &amp; pressure</h1>
      <MatchCharts />
      <PressurePanel matchId={id} />
    </div>
  );
}
