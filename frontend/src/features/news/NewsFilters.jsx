import { Input } from "@/components/ui/input";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Switch } from "@/components/ui/switch";
import { AI_STATUS, pretty } from "@/features/news/quality";

const FACETS = [
  ["publisher", "Publisher"], ["source_type", "Source type"], ["region", "Region"], ["sectors", "Sector", "sector"],
  ["industries", "Industry", "industry"], ["asset_classes", "Asset class", "asset_class"], ["category", "Event category"], ["tickers", "Ticker", "ticker"],
];
const PRESETS = [["all", "All (archive)"], ["today", "Today"], ["7d", "Last 7 days"], ["30d", "Last 30 days"], ["ytd", "Year to date"], ["custom", "Custom"]];

export function NewsFilters({ facets, filters, setFilters }) {
  const set = (k, v) => setFilters((f) => ({ ...f, [k]: v }));
  return (
    <div className="mq-panel flex flex-wrap items-end gap-2 p-3" data-testid="news-filters">
      <Input value={filters.q} onChange={(e) => set("q", e.target.value)} placeholder="Search headlines, descriptions, publishers…"
        className="h-8 w-64 bg-mq-input text-xs" data-testid="news-search-input" />
      <Select value={filters.preset} onValueChange={(v) => set("preset", v)}>
        <SelectTrigger className="h-8 w-36 bg-mq-input text-xs" data-testid="news-date-preset"><SelectValue /></SelectTrigger>
        <SelectContent>{PRESETS.map(([v, l]) => <SelectItem key={v} value={v}>{l}</SelectItem>)}</SelectContent>
      </Select>
      {filters.preset === "custom" && (
        <>
          <Input type="date" value={filters.from} onChange={(e) => set("from", e.target.value)} className="h-8 w-36 bg-mq-input text-xs" data-testid="news-date-from" />
          <Input type="date" value={filters.to} onChange={(e) => set("to", e.target.value)} className="h-8 w-36 bg-mq-input text-xs" data-testid="news-date-to" />
        </>
      )}
      {FACETS.map(([facet, label, param]) => {
        const key = param || facet;
        const values = facets?.[facet] || [];
        return (
          <Select key={facet} value={filters[key] || "__all"} onValueChange={(v) => set(key, v === "__all" ? "" : v)}>
            <SelectTrigger className="h-8 w-36 bg-mq-input text-xs" data-testid={`news-filter-${key}`}><SelectValue placeholder={label} /></SelectTrigger>
            <SelectContent>
              <SelectItem value="__all">{label}: all</SelectItem>
              {values.length === 0 && <SelectItem value="__none" disabled>No values in stored news</SelectItem>}
              {values.map((v) => <SelectItem key={v} value={v}>{pretty(v)}</SelectItem>)}
            </SelectContent>
          </Select>
        );
      })}
      <Select value={filters.ai_status || "__all"} onValueChange={(v) => set("ai_status", v === "__all" ? "" : v)}>
        <SelectTrigger className="h-8 w-40 bg-mq-input text-xs" data-testid="news-filter-ai-status"><SelectValue /></SelectTrigger>
        <SelectContent><SelectItem value="__all">AI status: all</SelectItem>{Object.entries(AI_STATUS).map(([k, v]) => <SelectItem key={k} value={k}>{v.label}</SelectItem>)}</SelectContent>
      </Select>
      <Select value={String(filters.min_materiality ?? "__all")} onValueChange={(v) => set("min_materiality", v === "__all" ? undefined : Number(v))}>
        <SelectTrigger className="h-8 w-40 bg-mq-input text-xs" data-testid="news-filter-materiality"><SelectValue /></SelectTrigger>
        <SelectContent><SelectItem value="__all">AI materiality: any</SelectItem>{[30, 50, 70, 85].map((n) => <SelectItem key={n} value={String(n)}>AI materiality ≥ {n}</SelectItem>)}</SelectContent>
      </Select>
      <label className="flex h-8 items-center gap-2 text-xs text-mq-muted">
        <Switch checked={filters.unread} onCheckedChange={(v) => set("unread", v)} data-testid="news-filter-unread" />Unread only
      </label>
    </div>
  );
}
