import { Partnerships } from "@/features/partnerships";
import { Scorecard } from "@/features/scorecard";

export default function ScorecardPage() {
  return <Scorecard partnerships={<Partnerships />} />;
}
