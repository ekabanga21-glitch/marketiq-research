import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Skeleton } from "@/components/ui/skeleton";
import { DataBadge } from "@/components/data/DataBadge";
import { useWorkspace } from "@/context/WorkspaceContext";
import { formatNumber, formatTimestamp } from "@/lib/format";
import { LineSeries } from "@/features/markets/HistoryChart";
import { CollectButton, PageHead, Tabs } from "@/features/markets/MarketsPage";
import { YieldsPanel } from "@/features/markets/YieldsPanel";
import { AddToResearch } from "@/features/notebook/AddToResearch";
import { ForecastsPanel } from "@/features/markets/ForecastsPanel";

function Pick({ value, onChange, options, all, testId }) {
  return (
    <Select value={value || "__all"} onValueChange={(v) => onChange(v === "__all" ? "" : v)}>
      <SelectTrigger className="h-8 w-48 bg-mq-input text-xs" data-testid={testId}><SelectValue /></SelectTrigger>
      <SelectContent><SelectItem value="__all">{all}</SelectItem>{options.map(([k, l]) => <SelectItem key={k} value={k}>{l}</SelectItem>)}</SelectContent>
    </Select>
  );
}

function SeriesDetail({ id }) {
  const { api, timeZone, locale } = useWorkspace();
  const [years, setYears] = useState(10);
  const { data } = useQuery({ queryKey: ["macro", "series", id, years], queryFn: async () => (await api.get(`/macro/series/${id}`, { params: { years } })).data });
  if (!data) return <Skeleton className="h-64" />;
  const r = data.row;
  return (
    <div className="space-y-2" data-testid="macro-series-detail">
      <p className="text-sm font-medium">{r.title || r.label}</p>
      <p className="text-[11px] text-mq-muted">{r.units} · {r.frequency} · {r.seasonal_adjustment} · {r.country} · FRED {r.id}{r.release_name ? ` · release: ${r.release_name}` : ""}</p>
      <div className="flex gap-1">{[1, 5, 10, 25].map((y) => <button key={y} type="button" onClick={() => setYears(y)} className={`h-6 rounded-[3px] px-2 font-mono text-[10px] ${years === y ? "bg-mq-accent text-white" : "text-mq-muted hover:bg-mq-hover"}`} data-testid={`macro-years-${y}`}>{y}Y</button>)}</div>
      {data.series.length > 1 ? <LineSeries data={data.series.map(([d, v]) => ({ date: d, value: v }))} keys={["value"]} names={{ value: r.units_short }} /> : <p className="text-xs text-mq-muted">No stored observations.</p>}
      <p className="text-[10px] text-mq-muted">Observation date = reference period. Current value in effect since (FRED vintage start, may reflect a later revision): {r.published_at || "n/a"} · retrieved {r.retrieved_at ? formatTimestamp(r.retrieved_at, timeZone, locale) : "n/a"}. {r.vintage_note} Revisions observed by MarketIQ for latest point: {r.revisions_observed}.</p>
    </div>
  );
}

function Indicators() {
  const { api, locale } = useWorkspace();
  const [category, setCategory] = useState("");
  const [country, setCountry] = useState("");
  const [sel, setSel] = useState("CPIAUCSL");
  const { data, isLoading } = useQuery({ queryKey: ["macro", category, country], queryFn: async () => (await api.get("/macro", { params: { category: category || undefined, country: country || undefined } })).data });
  const fmt = (v) => (v == null ? "—" : formatNumber(v, locale, Math.abs(v) >= 1000 ? 0 : 2));
  return (
    <div className="space-y-3">
      <div className="flex flex-wrap gap-2">
        <Pick value={category} onChange={setCategory} options={Object.entries(data?.categories || {})} all="All categories" testId="macro-filter-category" />
        <Pick value={country} onChange={setCountry} options={(data?.countries || []).map((c) => [c, c])} all="All countries" testId="macro-filter-country" />
      </div>
      {isLoading && <Skeleton className="h-64" />}
      {data && (
        <div className="grid gap-3 xl:grid-cols-5">
          <section className="mq-panel overflow-x-auto p-3 xl:col-span-3">
            <table className="w-full text-xs" data-testid="macro-table">
              <thead className="text-left text-[10px] uppercase text-mq-muted"><tr className="border-b border-mq-line">
                <th className="py-1.5">Indicator</th><th className="text-right">Latest</th><th className="text-right">Previous</th><th className="text-right">Change</th><th className="text-right">Y/Y</th><th>Status</th></tr></thead>
              <tbody>{data.items.map((r) => (
                <tr key={r.id} onClick={() => setSel(r.id)} className={`cursor-pointer border-b border-mq-line/60 hover:bg-mq-hover ${sel === r.id ? "bg-mq-accent/10" : ""}`} data-testid={`macro-row-${r.id}`}>
                  <td className="py-1.5"><span className="text-mq-text">{r.label}</span><span className="block text-[10px] text-mq-muted">{r.country} · {r.category_label} · {r.units_short || "?"} · {r.frequency_short} · {r.seasonal_adjustment || ""}</span></td>
                  <td className="mq-num text-right">{fmt(r.latest?.value)}<span className="block text-[10px] text-mq-muted">{r.latest?.date}</span>
                    {r.latest && <span onClick={(e) => e.stopPropagation()} role="presentation"><AddToResearch refType="econ" refId={`${r.id}|${r.latest.date}`} label="Research" testId={`macro-research-${r.id}`} /></span>}</td>
                  <td className="mq-num text-right">{fmt(r.previous?.value)}<span className="block text-[10px] text-mq-muted">{r.previous?.date}</span></td>
                  <td className="mq-num text-right" title="Same units as the series">{fmt(r.change)}</td>
                  <td className="mq-num text-right">{r.yoy ? `${formatNumber(r.yoy.pct, locale, 1)}%` : "—"}</td>
                  <td><DataBadge status={r.status} testId={`macro-status-${r.id}`} /></td>
                </tr>))}</tbody>
            </table>
            <p className="mt-2 text-[10px] text-mq-muted">Change = latest − previous observation in the series' own units. Y/Y computed only from the observation exactly one year earlier. Source: FRED (latest vintage).</p>
          </section>
          <section className="mq-panel p-3 xl:col-span-2"><SeriesDetail key={sel} id={sel} /></section>
        </div>
      )}
    </div>
  );
}

export default function MacroPage() {
  const [tab, setTab] = useState("indicators");
  return (
    <div className="space-y-3" data-testid="macro-view">
      <PageHead eyebrow="Macroeconomics" title="Macroeconomics" note="Actual observations (FRED), Treasury curve and credit, and official IMF forecasts — shown separately and never interchanged with consensus.">
        <CollectButton jobs={["macro", "history", "calendar", "forecasts"]} />
      </PageHead>
      <Tabs tabs={[["indicators", "Indicators"], ["yields", "Yield curve & credit"], ["forecasts", "Official forecasts"]]} value={tab} onChange={setTab} testId="macro-tab" />
      {tab === "indicators" && <Indicators />}
      {tab === "yields" && <YieldsPanel />}
      {tab === "forecasts" && <ForecastsPanel />}
    </div>
  );
}
