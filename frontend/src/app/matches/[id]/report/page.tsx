import { InningsReportPanel } from "@/features/report";

export default async function ReportPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  return <InningsReportPanel matchId={id} />;
}
