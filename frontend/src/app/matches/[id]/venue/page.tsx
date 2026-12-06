import { DewImpactPanel, VenueOverviewPanel } from "@/features/venue";

export default async function VenuePage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  return (
    <div className="space-y-6">
      <VenueOverviewPanel matchId={id} />
      <DewImpactPanel matchId={id} />
    </div>
  );
}
