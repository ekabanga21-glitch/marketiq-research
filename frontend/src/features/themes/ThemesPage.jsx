import { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { AlertTriangle, ExternalLink, Sparkles } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { StatusPill } from "@/components/data/DataBadge";
import { useWorkspace } from "@/context/WorkspaceContext";
import { errorMessage } from "@/lib/api";
import { formatTimestamp, formatUsd } from "@/lib/format";
import { EVOLUTION, ThemeList } from "@/features/themes/ThemeCard";

const PERIODS = [["day", "Day"], ["week", "Week"], ["month", "Month"], ["year", "Year"]];
const FACETS = [["region", "Region"], ["sector", "Sector"], ["industry", "Industry"], ["asset_class", "Asset class"]];

function Coverage({ c, timeZone, locale }) {
  const full = c.coverage_pct >= 90;
  return (
    <div className={`flex items-start gap-2 rounded-[3px] border p-2 text-xs ${full ? "border-mq-line" : "border-mq-warn/40 bg-mq-warn/10"}`} data-testid="themes-coverage">
      {!full && <AlertTriangle className="mt-0.5 h-3.5 w-3.5 text-mq-warn" />}
      <p>Archive coverage for this {c.period}: <b className="mq-num">{c.coverage_pct}%</b> (collection started {c.collection_started_at ? formatTimestamp(c.collection_started_at, timeZone, locale) : "never"}).
        {" "}{c.events_in_period} events in period, {c.analyzed_in_period} AI-analysed.
        {!full && " MarketIQ has only recently started collecting news — this is not a complete narrative for the period, and theme evolution is shown as Insufficient History."}</p>
    </div>
  );
}

export default function ThemesPage() {
  const { api, timeZone, locale } = useWorkspace();
  const qc = useQueryClient();
  const [period, setPeriod] = useState("week");
  const [filters, setFilters] = useState({});
  const [busy, setBusy] = useState(false);
  const params = { period, ...Object.fromEntries(Object.entries(filters).filter(([, v]) => v)) };
  const { data, isLoading, isError, error } = useQuery({ queryKey: ["themes", params], queryFn: async () => (await api.get("/themes", { params })).data });

  const generate = async () => {
    setBusy(true);
    try {
      const { data: run } = await api.post("/themes/generate", params, { timeout: 180000 });
      toast[run.status === "generated" ? "success" : "warning"](run.status === "generated" ? `${run.themes.length} theme(s) generated` : "Insufficient evidence for themes");
      qc.invalidateQueries({ queryKey: ["themes"] }); qc.invalidateQueries({ queryKey: ["usage"] });
    } catch (err) { toast.error(errorMessage(err)); } finally { setBusy(false); }
  };
  const run = data?.run;
  return (
    <div className="space-y-3" data-testid="themes-view">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <p className="mq-eyebrow">Intelligence · Market Themes</p>
          <h1 className="mt-1 text-xl font-semibold tracking-tight sm:text-2xl">Market Themes & Narratives</h1>
          <p className="mt-1 max-w-3xl text-xs text-mq-muted">AI-synthesised from already-analysed events only. Evolution and relevance are computed deterministically from stored observations. Generated only when you press Generate.</p>
        </div>
        <Button size="sm" className="h-8 text-xs" onClick={generate} disabled={busy || !data} data-testid="themes-generate-button">
          <Sparkles className="mr-1.5 h-3.5 w-3.5" />{busy ? "Generating…" : "Generate themes"}
        </Button>
      </div>
      <div className="mq-panel flex flex-wrap items-center gap-2 p-3" data-testid="themes-filters">
        <div className="flex gap-1" role="tablist">
          {PERIODS.map(([k, l]) => <button key={k} type="button" role="tab" aria-selected={period === k} onClick={() => setPeriod(k)} data-testid={`themes-period-${k}`}
            className={`h-7 rounded-[3px] px-2.5 text-xs transition-colors ${period === k ? "bg-mq-accent text-white" : "text-mq-muted hover:bg-mq-hover hover:text-mq-text"}`}>{l}</button>)}
        </div>
        {FACETS.map(([k, label]) => (
          <Select key={k} value={filters[k] || "__all"} onValueChange={(v) => setFilters((f) => ({ ...f, [k]: v === "__all" ? "" : v }))}>
            <SelectTrigger className="h-8 w-40 bg-mq-input text-xs" data-testid={`themes-filter-${k}`}><SelectValue /></SelectTrigger>
            <SelectContent><SelectItem value="__all">{label}: all</SelectItem>
              {(data?.facets?.[k] || []).map((v) => <SelectItem key={v} value={v}>{v}</SelectItem>)}</SelectContent>
          </Select>
        ))}
      </div>
      {isLoading && <Skeleton className="h-64" />}
      {isError && <p className="mq-panel p-4 text-sm text-mq-neg">Could not load themes: {errorMessage(error)}</p>}
      {data && <Coverage c={data.coverage} timeZone={timeZone} locale={locale} />}
      {data && (
        <div className="mq-panel p-3 text-xs" data-testid="themes-run-meta">
          {run ? <p className="mq-num text-mq-muted">Generated {formatTimestamp(run.generated_at, timeZone, locale)} · {run.model} · {run.events_considered} analysed events considered
            {run.estimated_cost_usd != null && ` · est. ${formatUsd(run.estimated_cost_usd, locale, 4)}`}
            {data.outdated && <span className="ml-1 text-mq-warn" data-testid="themes-outdated">· New analysed events since generation — regenerate to include them</span>}</p>
            : <p className="text-mq-muted" data-testid="themes-not-generated">No themes generated for this period and filter yet. {data.analyzed_events_available} analysed event(s) available.</p>}
          {run?.limitations && <p className="mt-1 text-mq-muted" data-testid="themes-limitations">Limitations: {run.limitations}</p>}
          <p className="mt-1 text-[11px] text-mq-muted">Evolution labels: {Object.values(EVOLUTION).map((e) => e.label).join(" · ")}.</p>
        </div>
      )}
      {run?.themes?.length > 0 && <ThemeList themes={run.themes} />}
      {run && run.themes?.length === 0 && <p className="mq-panel p-4 text-xs text-mq-muted" data-testid="themes-empty"><StatusPill tone="" label="Insufficient evidence" /> No evidence-grounded themes for this selection.</p>}
      <p className="text-[11px] text-mq-muted"><ExternalLink className="inline h-3 w-3" /> Source links open the original publisher pages.</p>
    </div>
  );
}
