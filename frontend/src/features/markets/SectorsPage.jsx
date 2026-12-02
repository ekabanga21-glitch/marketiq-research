import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Skeleton } from "@/components/ui/skeleton";
import { ProxyBadge, StatusPill } from "@/components/data/DataBadge";
import { useWorkspace } from "@/context/WorkspaceContext";
import { formatNumber, formatTimestamp } from "@/lib/format";
import { QUALITY } from "@/features/news/quality";
import { HistoryChart } from "@/features/markets/HistoryChart";
import { CollectButton, PageHead, Tabs } from "@/features/markets/MarketsPage";

const PERIODS = [["1D", "Daily"], ["1W", "Weekly"], ["1M", "Monthly"], ["3M", "Quarterly"], ["YTD", "YTD"], ["1Y", "Annual"]];
const pct = (v, locale) => (v == null ? "n/a" : `${v > 0 ? "+" : ""}${formatNumber(v, locale, 2)}%`);
const tone = (v) => (v == null ? "text-mq-muted" : v > 0 ? "text-mq-pos" : v < 0 ? "text-mq-neg" : "text-mq-muted");

function Heatmap({ rows, locale, onSelect }) {
  const max = Math.max(1, ...rows.map((r) => Math.abs(r.excess_pp ?? 0)));
  return (
    <div className="grid grid-cols-2 gap-1 sm:grid-cols-4 lg:grid-cols-6" data-testid="sector-heatmap">
      {rows.map((r) => {
        const a = r.excess_pp == null ? 0 : Math.min(0.85, 0.15 + (Math.abs(r.excess_pp) / max) * 0.7);
        const bg = r.excess_pp == null ? "transparent" : r.excess_pp >= 0 ? `rgba(16,185,129,${a})` : `rgba(239,68,68,${a})`;
        return (
          <button key={r.id} type="button" onClick={() => onSelect(r)} style={{ background: bg }} data-testid={`sector-tile-${r.symbol}`}
            className="rounded-[3px] border border-mq-line p-2 text-left text-xs transition-transform hover:scale-[1.02]">
            <p className="font-medium">{r.sector}</p>
            <p className="mq-num">{pct(r.return_pct, locale)} <span className="text-[10px] opacity-80">({r.excess_pp == null ? "n/a" : `${r.excess_pp > 0 ? "+" : ""}${formatNumber(r.excess_pp, locale, 2)} pp`})</span></p>
          </button>
        );
      })}
    </div>
  );
}

function SectorIntel({ sector }) {
  const { api, timeZone, locale } = useWorkspace();
  const { data } = useQuery({ queryKey: ["sectors", "intel", sector], queryFn: async () => (await api.get("/sectors/intel", { params: { sector } })).data });
  if (!data) return null;
  return (
    <div className="space-y-2 text-xs" data-testid="sector-intel">
      <p className="mq-eyebrow">Related stored news ({sector})</p>
      {data.events.length ? <ul className="space-y-1">{data.events.map((e) => (
        <li key={e.id} className="flex items-start gap-1.5"><StatusPill tone={QUALITY[e.quality]?.tone} label={QUALITY[e.quality]?.label || e.quality} />
          <span>{e.headline} <span className="mq-num text-[10px] text-mq-muted">{formatTimestamp(e.published_at, timeZone, locale)}{e.ai_status === "analyzed" ? ` · AI materiality ${e.ai_materiality}` : ""}</span></span></li>))}</ul>
        : <p className="text-mq-muted">No stored events tagged with this sector yet (tags come from AI analysis or provider metadata).</p>}
      <p className="mq-eyebrow">Cached market themes</p>
      <p className="text-mq-muted">{data.themes.length ? data.themes.join(" · ") : "No cached themes mention this sector."}</p>
      <p className="text-[10px] text-mq-muted">Co-occurring news is not evidence that it caused the sector's price move.</p>
    </div>
  );
}

export default function SectorsPage() {
  const { api, locale } = useWorkspace();
  const [period, setPeriod] = useState("1M");
  const [sel, setSel] = useState(null);
  const { data, isLoading } = useQuery({ queryKey: ["sectors", period], queryFn: async () => (await api.get("/sectors", { params: { period } })).data });
  const rows = data?.rows || [];
  const ranked = [...rows].sort((a, b) => (a.rank ?? 99) - (b.rank ?? 99));
  return (
    <div className="space-y-3" data-testid="sectors-view">
      <PageHead eyebrow="Markets · Sector intelligence" title="Sectors" note={data?.method}><CollectButton jobs={["history"]} /></PageHead>
      {rows.flatMap((r) => (r.series_notes || []).map((n) => <p key={r.id + n} className="text-[11px] text-mq-warn" data-testid="sector-data-note">{r.name}: {n}</p>))}
      <Tabs tabs={PERIODS} value={period} onChange={setPeriod} testId="sectors-period" />
      {isLoading && <Skeleton className="h-64" />}
      {data && !rows.length && <p className="mq-panel p-4 text-xs text-mq-muted">{data.note || "No sector data collected yet."}</p>}
      {rows.length > 0 && (
        <>
          <p className="text-[11px] text-mq-muted" data-testid="sectors-asof">Common as-of date {data.as_of} · benchmark {data.benchmark.name}: {pct(data.benchmark.return_pct, locale)} · US sector ETF proxies (not global sectors)</p>
          <section className="mq-panel p-3"><Heatmap rows={ranked} locale={locale} onSelect={setSel} /></section>
          <div className="grid gap-3 xl:grid-cols-5">
            <section className="mq-panel overflow-x-auto p-3 xl:col-span-3">
              <table className="w-full text-xs" data-testid="sector-table">
                <thead className="text-left text-[10px] uppercase text-mq-muted"><tr className="border-b border-mq-line">
                  <th className="py-1.5">Rank</th><th>Sector (proxy)</th><th className="text-right">Absolute</th><th className="text-right">vs SPY</th><th className="text-right">Prior-period rank</th></tr></thead>
                <tbody>{ranked.map((r) => (
                  <tr key={r.id} className={`cursor-pointer border-b border-mq-line/60 hover:bg-mq-hover ${sel?.id === r.id ? "bg-mq-accent/10" : ""}`} onClick={() => setSel(r)} data-testid={`sector-row-${r.symbol}`}>
                    <td className="mq-num py-1.5">{r.rank ?? "—"}</td>
                    <td><span className="mr-1.5">{r.sector}</span><ProxyBadge target={r.proxy_for} instrument={r.symbol} testId={`sector-proxy-${r.symbol}`} /></td>
                    <td className={`mq-num text-right ${tone(r.return_pct)}`}>{pct(r.return_pct, locale)}</td>
                    <td className={`mq-num text-right ${tone(r.excess_pp)}`}>{r.excess_pp == null ? "n/a" : `${r.excess_pp > 0 ? "+" : ""}${formatNumber(r.excess_pp, locale, 2)} pp`}</td>
                    <td className="mq-num text-right text-mq-muted">{r.prior_rank ?? "n/a"}{r.prior_rank && r.rank ? ` (${r.prior_rank - r.rank >= 0 ? "▲" : "▼"}${Math.abs(r.prior_rank - r.rank)})` : ""}</td>
                  </tr>))}</tbody>
              </table>
            </section>
            <section className="mq-panel space-y-3 p-3 xl:col-span-2">
              <p className="text-xs text-mq-muted">{sel ? `${sel.sector} (${sel.symbol}) vs SPY` : "Select a sector to compare with SPY"}</p>
              {sel && <HistoryChart key={sel.id} ids={[sel.id, "etf:spy.us"]} available={["1W", "1M", "3M", "6M", "YTD", "1Y"]} defaultPeriod={period === "1D" ? "1W" : period} testId="sector-chart" />}
              {sel && <SectorIntel sector={sel.sector} />}
            </section>
          </div>
        </>
      )}
    </div>
  );
}
