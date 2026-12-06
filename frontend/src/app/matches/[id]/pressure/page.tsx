import { redirect } from "next/navigation";

/** The Pressure Index now lives on the Live tab (ADR 0005). */
export default async function PressurePage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  redirect(`/matches/${id}`);
}
