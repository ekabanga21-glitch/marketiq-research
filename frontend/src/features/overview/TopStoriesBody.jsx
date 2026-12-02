import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { Layers } from "lucide-react";
import { StatusPill } from "@/components/data/DataBadge";
import { useWorkspace } from "@/context/WorkspaceContext";
import { formatTimestamp } from "@/lib/format";
import { QUALITY } from "@/features/news/quality";

export function TopStoriesBody() {
  const { api, timeZone, locale } = useWorkspace();
  const since = new Date(Date.now() - 7 * 864e5).toISOString();
  const { data } = useQuery({ queryKey: ["news", "top", since.slice(0, 13)], queryFn: async () => (await api.get("/news/events", { params: { sort: "priority", limit: 6, date_from: since } })).data });
  const stats = useQuery({ queryKey: ["news", "stats"], queryFn: async () => (await api.get("/news/stats")).data });
  return (
    <div className="flex flex-1 flex-col justify-between gap-2" data-testid="top-stories-body">
      {!data?.items?.length ? (
        <p className="text-xs text-mq-muted" data-testid="top-stories-empty">No stored news events in the last 7 days. Enable a news source in Data Sources and collect.</p>
      ) : (
        <ul className="space-y-1.5">
          {data.items.map((e) => (
            <li key={e.id} className="flex items-start gap-2 text-xs" data-testid={`top-story-${e.id}`}>
              <StatusPill tone={(QUALITY[e.effective_quality] || QUALITY.unclassified).tone} label={(QUALITY[e.effective_quality] || QUALITY.unclassified).label} />
              <span className="flex-1"><span className="text-mq-text">{e.headline}</span>
                <span className="mq-num ml-1 text-[10px] text-mq-muted">{e.publishers[0]} · {formatTimestamp(e.last_published_at, timeZone, locale)}</span>
                {e.ai?.status === "analyzed" && <span className="mq-num ml-1 text-[10px] text-mq-accent" data-testid={`top-story-ai-${e.id}`}>AI materiality {e.ai.materiality} · {formatTimestamp(e.ai.analyzed_at, timeZone, locale)}</span>}
                {e.article_count > 1 && <span className="ml-1 inline-flex items-center gap-0.5 text-[10px] text-mq-accent"><Layers className="h-3 w-3" />{e.article_count}</span>}</span>
            </li>
          ))}
        </ul>
      )}
      <div className="flex flex-wrap items-center gap-x-3 border-t border-mq-line pt-2 text-[11px] text-mq-muted">
        <span className="mq-eyebrow">Prioritized by your overrides, AI materiality where analysed, else keyword rules — not verified market impact</span>
        <span className="mq-num">Last collection: {stats.data?.last_success_at ? formatTimestamp(stats.data.last_success_at, timeZone, locale) : "never"}</span>
        <Link to="/news" className="text-mq-accent hover:underline" data-testid="top-stories-open-news">Open News Center</Link>
      </div>
    </div>
  );
}
