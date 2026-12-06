import { BallDecisionsCard } from "@/features/decisions";
import { FieldView } from "@/features/fieldview";

export default async function FieldPage({
  params,
  searchParams,
}: {
  params: Promise<{ id: string }>;
  searchParams: Promise<{ ball?: string }>;
}) {
  const { id } = await params;
  const { ball } = await searchParams;
  const seq = Number(ball);
  const picked = Number.isInteger(seq) && seq > 0 ? seq : undefined;
  return (
    <>
      <FieldView matchId={id} ball={picked} />
      {picked !== undefined && <BallDecisionsCard matchId={id} ball={picked} />}
    </>
  );
}
