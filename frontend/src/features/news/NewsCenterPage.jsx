import { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { AlertTriangle, Layers, RefreshCw } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { StatusPill } from "@/components/data/DataBadge";
import { useWorkspace } from "@/context/WorkspaceContext";
import { errorMessage } from "@/lib/api";
import { formatNumber, formatTimestamp } from "@/lib/format";
import { NewsFilters } from "@/features/news/NewsFilters";
import { ArticleCard, EventSheet } from "@/features/news/NewsItems";
import { QUALITY, pretty, presetRange } from "@/features/news/quality";

const TABS = [["priority", "Prioritized"], ["latest", "Latest"], ["material", "Material"], ["emerging", "Emerging"],
  ["contextual", "Contextual"], ["noise", "Potential noise"], ["saved", "Saved"]];
const EMPTY = { q: "", preset: "all", from: "", to: "", unread: false };

function Stat({ label, value, testId }) {
  return <div><p className="mq-eyebrow">{label}</p><p className="mq-num text-sm" data-testid={testId}>{value}</p></div>;
}

function EventRow({ e, onOpen, timeZone, locale }) {
  const q = QUALITY[e.effective_quality] || QUALITY.unclassified;
  return (
    <button type="button" onClick={() => onOpen(e.id)} className="block w-full border-b border-mq-line px-3 py-2.5 text-left transition-colors last:border-0 hover:bg-mq-hover" data-testid={`news-event-${e.id}`}>
      <div className="flex flex-wrap items-center gap-1.5">
        <StatusPill tone={q.tone} label={q.label} />
        <span className="font-mono text-[10px] uppercase text-mq-muted">{pretty(e.category)}</span>
        {e.article_count > 1 && <span className="inline-flex items-center gap-1 font-mono text-[10px] text-mq-accent"><Layers className="h-3 w-3" />{e.article_count} sources</span>}
      </div>
      <p className="mt-1 text-sm font-medium">{e.headline}</p>
      <p className="mq-num mt-0.5 text-[11px] text-mq-muted">{e.publishers.join(", ")} · {formatTimestamp(e.last_published_at, timeZone, locale)} · {e.regions.join(", ")}</p>
    </button>
  );
}

export default function NewsCenterPage() {
  const { api, timeZone, locale } = useWorkspace();
  const qc = useQueryClient();
  const [tab, setTab] = useState("priority");
  const [filters, setFilters] = useState(EMPTY);
  const [openEvent, setOpenEvent] = useState(null);
  const [collecting, setCollecting] = useState(false);
  const [page, setPage] = useState(0);
  const PAGE = 30;

  const stats = useQuery({ queryKey: ["news", "stats"], queryFn: async () => (await api.get("/news/stats")).data });
  const params = Object.fromEntries(Object.entries({
    ...presetRange(filters.preset, filters), q: filters.q, publisher: filters.publisher, source_type: filters.source_type, region: filters.region,
    sector: filters.sector, industry: filters.industry, asset_class: filters.asset_class, category: filters.category, ticker: filters.ticker,
    unread: filters.unread || undefined, quality: QUALITY[tab] ? tab : undefined, saved: tab === "saved" || undefined,
    sort: tab === "priority" ? "priority" : "latest", limit: PAGE, skip: page * PAGE,
  }).filter(([, v]) => v));
  const articleMode = tab === "latest" || tab === "saved";
  const list = useQuery({
    queryKey: ["news", articleMode ? "articles" : "events", params],
    queryFn: async () => (await api.get(articleMode ? "/news/articles" : "/news/events", { params })).data,
  });

  const collect = async () => {
    setCollecting(true);
    try {
      const { data } = await api.post("/news/collect", null, { timeout: 180000 });
      toast[data.status === "success" ? "success" : "warning"](`Collection ${data.status}: ${data.counts?.inserted ?? 0} new, ${data.counts?.skipped_existing ?? 0} already stored`);
      qc.invalidateQueries({ queryKey: ["news"] }); qc.invalidateQueries({ queryKey: ["system-status"] }); qc.invalidateQueries({ queryKey: ["usage"] });
    } catch (err) { toast.error(errorMessage(err)); } finally { setCollecting(false); }
  };

  const s = stats.data;
  const lastRun = s?.runs?.[0];
  const stale = s?.last_success_at && Date.now() - new Date(s.last_success_at) > 3 * 3600e3;
  return (
    <div className="space-y-3" data-testid="news-center-view">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <p className="mq-eyebrow">Intelligence · News Center</p>
          <h1 className="mt-1 text-xl font-semibold tracking-tight sm:text-2xl">News Center</h1>
          <p className="mt-1 text-xs text-mq-muted">Headlines and publisher descriptions only. Classifications are transparent keyword rules, not judgements of truth or market impact.</p>
        </div>
        <Button size="sm" className="h-8 text-xs" onClick={collect} disabled={collecting} data-testid="news-collect-button">
          <RefreshCw className={`mr-1.5 h-3.5 w-3.5 ${collecting ? "animate-spin" : ""}`} />{collecting ? "Collecting…" : "Collect now"}
        </Button>
      </div>

      {s && (
        <div className="mq-panel flex flex-wrap items-center gap-6 p-3" data-testid="news-stats">
          <Stat label="Articles" value={formatNumber(s.articles, locale)} testId="news-stat-articles" />
          <Stat label="Unique events" value={formatNumber(s.events, locale)} testId="news-stat-events" />
          <Stat label="Exact duplicates" value={formatNumber(s.duplicates, locale)} testId="news-stat-duplicates" />
          <Stat label="Multi-source events" value={formatNumber(s.multi_source_events, locale)} testId="news-stat-multi" />
          <Stat label="Unread" value={formatNumber(s.unread, locale)} testId="news-stat-unread" />
          <Stat label="Last successful collection" value={s.last_success_at ? formatTimestamp(s.last_success_at, timeZone, locale) : "Never"} testId="news-stat-last-success" />
        </div>
      )}
      {s && s.articles === 0 && (
        <div className="mq-panel p-4 text-sm" data-testid="news-config-required">
          No news stored yet. Enable <b>Official releases (RSS)</b> (no key) or Finnhub (key required) under System → Data Sources, then use “Collect now”.
        </div>
      )}
      {(stale || (lastRun && lastRun.errors?.length > 0)) && (
        <div className="flex items-start gap-2 rounded-[3px] border border-mq-warn/40 bg-mq-warn/10 p-2 text-xs" data-testid="news-collection-warning">
          <AlertTriangle className="mt-0.5 h-3.5 w-3.5 text-mq-warn" />
          <div>{stale && <p>News may be stale: last successful collection over 3 hours ago.</p>}
            {lastRun?.errors?.map((e) => <p key={e}>Last run ({lastRun.status}): {e}</p>)}</div>
        </div>
      )}

      <div className="flex flex-wrap gap-1" role="tablist">
        {TABS.map(([k, l]) => (
          <button key={k} type="button" role="tab" aria-selected={tab === k} onClick={() => { setTab(k); setPage(0); }} data-testid={`news-tab-${k}`}
            className={`h-7 rounded-[3px] px-2.5 text-xs transition-colors ${tab === k ? "bg-mq-accent text-white" : "text-mq-muted hover:bg-mq-hover hover:text-mq-text"}`}>
            {l}{s?.by_quality?.[k] !== undefined ? ` (${s.by_quality[k]})` : ""}
          </button>
        ))}
      </div>
      <NewsFilters facets={s?.facets} filters={filters} setFilters={(fn) => { setFilters(fn); setPage(0); }} />

      <div className="mq-panel" data-testid="news-list">
        {list.isLoading && <Skeleton className="h-64" />}
        {list.isError && <p className="p-4 text-sm text-mq-neg">Could not load news: {errorMessage(list.error)}</p>}
        {list.data && <p className="mq-eyebrow border-b border-mq-line px-3 py-2" data-testid="news-result-count">{list.data.total} {articleMode ? "articles" : "events"}</p>}
        {list.data?.items?.length === 0 && <p className="p-4 text-xs text-mq-muted" data-testid="news-empty">No stored news matches these filters.</p>}
        {articleMode
          ? <div className="px-3">{list.data?.items?.map((a) => <ArticleCard key={a.id} a={a} />)}</div>
          : list.data?.items?.map((e) => <EventRow key={e.id} e={e} onOpen={setOpenEvent} timeZone={timeZone} locale={locale} />)}
        {list.data && list.data.total > PAGE && (
          <div className="flex items-center justify-between border-t border-mq-line px-3 py-2 text-xs" data-testid="news-pagination">
            <Button variant="ghost" size="sm" className="h-7 text-xs" disabled={page === 0} onClick={() => setPage((p) => p - 1)} data-testid="news-page-prev">Previous</Button>
            <span className="mq-num text-mq-muted" data-testid="news-page-indicator">Page {page + 1} of {Math.ceil(list.data.total / PAGE)}</span>
            <Button variant="ghost" size="sm" className="h-7 text-xs" disabled={(page + 1) * PAGE >= list.data.total} onClick={() => setPage((p) => p + 1)} data-testid="news-page-next">Next</Button>
          </div>
        )}
      </div>
      <EventSheet eventId={openEvent} onClose={() => setOpenEvent(null)} />
    </div>
  );
}
