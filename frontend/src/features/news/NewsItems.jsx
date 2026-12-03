import { useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { Bookmark, BookmarkCheck, ExternalLink, Eye, EyeOff } from "lucide-react";
import { Sheet, SheetContent, SheetHeader, SheetTitle } from "@/components/ui/sheet";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { StatusPill } from "@/components/data/DataBadge";
import { useWorkspace } from "@/context/WorkspaceContext";
import { errorMessage } from "@/lib/api";
import { formatTimestamp } from "@/lib/format";
import { QUALITY, RELATION, pretty } from "@/features/news/quality";
import { EventAnalysis } from "@/features/news/EventAnalysis";
import { AddToResearch } from "@/features/notebook/AddToResearch";

export function ArticleCard({ a, compact = false }) {
  const { api, timeZone, locale } = useWorkspace();
  const qc = useQueryClient();
  const q = QUALITY[a.effective_quality] || QUALITY.unclassified;
  const patch = async (body) => {
    try { await api.patch(`/news/articles/${a.id}`, body); qc.invalidateQueries({ queryKey: ["news"] }); }
    catch (err) { toast.error(errorMessage(err)); }
  };
  return (
    <div className={`border-b border-mq-line py-2.5 last:border-0 ${a.read ? "opacity-70" : ""}`} data-testid={`news-article-${a.id}`}>
      <div className="flex flex-wrap items-center gap-1.5">
        <StatusPill tone={q.tone} label={q.label} testId={`article-quality-${a.id}`} />
        {a.quality_override && <span className="font-mono text-[9px] uppercase text-mq-warn">Manual override</span>}
        {!a.quality_override && a.quality_ai && <span className="font-mono text-[9px] uppercase text-mq-accent">AI-assessed</span>}
        <span className="font-mono text-[10px] uppercase text-mq-muted">{RELATION[a.relation]}</span>
        <span className="font-mono text-[10px] uppercase text-mq-muted">· {pretty(a.content_type)}</span>
      </div>
      <a href={a.url} target="_blank" rel="noopener noreferrer nofollow" onClick={() => !a.read && patch({ read: true })}
        className="mt-1 block text-sm font-medium text-mq-text hover:text-mq-accent" data-testid={`article-link-${a.id}`}>
        {a.headline} <ExternalLink className="inline h-3 w-3" aria-hidden="true" />
      </a>
      {!compact && a.description && <p className="mt-1 line-clamp-3 text-xs text-mq-muted">{a.description}</p>}
      <p className="mq-num mt-1 text-[11px] text-mq-muted">
        {a.publisher}{a.author ? ` · ${a.author}` : ""} · {formatTimestamp(a.published_at, timeZone, locale)} · {a.region} · {pretty(a.category)}
        {a.tickers?.length ? ` · ${a.tickers.join(", ")}` : ""}
      </p>
      {!compact && <ul className="mt-1 text-[11px] text-mq-muted">{a.quality_reasons.map((r) => <li key={r}>– {r}</li>)}</ul>}
      <div className="mt-1.5 flex flex-wrap items-center gap-2">
        <AddToResearch refType="news_article" refId={a.id} testId={`article-research-${a.id}`} />
        <button type="button" onClick={() => patch({ bookmarked: !a.bookmarked })} className="inline-flex items-center gap-1 text-[11px] text-mq-muted hover:text-mq-text" data-testid={`article-bookmark-${a.id}`}>
          {a.bookmarked ? <BookmarkCheck className="h-3.5 w-3.5 text-mq-accent" /> : <Bookmark className="h-3.5 w-3.5" />}{a.bookmarked ? "Saved" : "Save"}
        </button>
        <button type="button" onClick={() => patch({ read: !a.read })} className="inline-flex items-center gap-1 text-[11px] text-mq-muted hover:text-mq-text" data-testid={`article-read-${a.id}`}>
          {a.read ? <EyeOff className="h-3.5 w-3.5" /> : <Eye className="h-3.5 w-3.5" />}{a.read ? "Mark unread" : "Mark read"}
        </button>
        <Select value={a.quality_override || "none"} onValueChange={(v) => patch({ quality_override: v })}>
          <SelectTrigger className="h-6 w-44 bg-mq-input text-[11px]" data-testid={`article-override-${a.id}`}><SelectValue /></SelectTrigger>
          <SelectContent>
            <SelectItem value="none">{a.quality_ai ? `AI (${QUALITY[a.quality_ai]?.label}) · rules: ${QUALITY[a.quality]?.label}` : `Rule-based (${QUALITY[a.quality]?.label})`}</SelectItem>
            {Object.entries(QUALITY).map(([k, v]) => <SelectItem key={k} value={k}>Override: {v.label}</SelectItem>)}
          </SelectContent>
        </Select>
      </div>
    </div>
  );
}

export function EventSheet({ eventId, onClose }) {
  const { api, timeZone, locale } = useWorkspace();
  const { data, isError, error } = useQuery({ queryKey: ["news", "event", eventId], queryFn: async () => (await api.get(`/news/events/${eventId}`)).data, enabled: !!eventId,
    refetchInterval: (q) => (q.state.data?.event?.ai?.status === "pending" ? 4000 : false) });
  const sourceIndex = Object.fromEntries((data?.articles || []).filter((a) => a.relation !== "duplicate").map((a, i) => [a.id, `S${i + 1} ${a.publisher}`]));
  return (
    <Sheet open={!!eventId} onOpenChange={(o) => !o && onClose()}>
      <SheetContent className="w-full overflow-y-auto sm:max-w-xl" data-testid="news-event-sheet">
        <SheetHeader><SheetTitle className="text-base">{data?.event.headline || (isError ? "Could not load event" : "Loading…")}</SheetTitle></SheetHeader>
        {isError && <p className="mt-2 text-xs text-mq-neg">{errorMessage(error)}</p>}
        {data && (
          <div className="mt-3 space-y-3">
            <p className="mq-num text-[11px] text-mq-muted">
              {data.event.article_count} source report(s) · {data.event.publishers.join(", ")} · first {formatTimestamp(data.event.first_published_at, timeZone, locale)}
            </p>
            <AddToResearch refType="news_event" refId={data.event.id} label="Add event to research" testId="event-research" />
            <EventAnalysis event={data.event} analysis={data.analysis} sourceIndex={sourceIndex} />
            <p className="mq-eyebrow">Sources ({data.articles.length}) — rule-based classification shown per source; your overrides take precedence over AI and rules</p>
            <div data-testid="news-event-sources">{data.articles.map((a) => <ArticleCard key={a.id} a={a} />)}</div>
          </div>
        )}
      </SheetContent>
    </Sheet>
  );
}
