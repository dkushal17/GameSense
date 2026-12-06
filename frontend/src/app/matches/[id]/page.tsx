import { BallFeed } from "@/features/ball-feed";
import { ShotPopup } from "@/features/fieldview";

export default async function LivePage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  return <BallFeed latestSlot={<ShotPopup matchId={id} />} />;
}
