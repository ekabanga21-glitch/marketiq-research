import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { useWorkspace } from "@/context/WorkspaceContext";
import { formatTimestamp } from "@/lib/format";

export function BriefingWidget() {
  const { api, timeZone, locale } = useWorkspace();
  const { data } = useQuery({ queryKey: ["briefings-overview"], queryFn: async () => (await api.get("/briefings-overview")).data, refetchInterval: 120000 });
  const b = data?.latest_daily;
  return (
    <div className="flex flex-1 flex-col gap-2 text-xs" data-testid="briefing-widget">
      {b ? (
        <Link to={`/briefings?id=${b.id}`} className="hover:underline" data-testid="widget-latest-briefing">
          Daily briefing {b.for_date} · {Object.values(b.counts).reduce((x, y) => x + y, 0)} observations · generated {formatTimestamp(b.generated_at, timeZone, locale)}
        </Link>
      ) : <p className="text-mq-muted" data-testid="widget-no-briefing">No daily briefing yet. <Link to="/briefings" className="text-mq-accent">Generate one</Link>.</p>}
      <Link to="/alerts" className="text-mq-accent hover:underline" data-testid="widget-unread-alerts">{data?.unread ?? 0} unread alert(s)</Link>
      <ul className="space-y-0.5">{data?.recent_alerts?.map((a) => <li key={a.id} className="truncate text-mq-muted">{a.title}</li>)}</ul>
      <div className="border-t border-mq-line pt-1">
        <p className="mq-eyebrow">Upcoming known events</p>
        <ul className="space-y-0.5">{data?.upcoming?.slice(0, 4).map((u) => <li key={u.source.id} className="truncate text-mq-muted">{u.text}</li>)}</ul>
      </div>
    </div>
  );
}
