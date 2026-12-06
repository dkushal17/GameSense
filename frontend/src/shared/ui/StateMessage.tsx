import { Card } from "./Card";

export function StateMessage({
  title,
  body,
  tone = "neutral",
  action,
}: {
  title: string;
  body?: React.ReactNode;
  tone?: "neutral" | "error";
  action?: React.ReactNode;
}) {
  return (
    <Card className="px-6 py-10 text-center" role={tone === "error" ? "alert" : "status"}>
      <p className={tone === "error" ? "font-semibold text-wicket" : "font-semibold"}>{title}</p>
      {body && <div className="mx-auto mt-2 max-w-sm text-sm text-muted">{body}</div>}
      {action && <div className="mt-5">{action}</div>}
    </Card>
  );
}
