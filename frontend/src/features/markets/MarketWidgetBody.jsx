import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { useWorkspace } from "@/context/WorkspaceContext";
import { formatNumber } from "@/lib/format";
import { InstrumentTable } from "@/features/markets/InstrumentTable";
import { HistoryChart } from "@/features/markets/HistoryChart";
import { useCalendar } from "@/features/markets/CalendarPage";

const GROUP = { global_indices: ["equities", ["idx:spx", "idx:ndx", "idx:sxxp", "idx:ukx", "idx:dax", "idx:n225", "idx:hsi", "idx:ssec"]],
  treasury_yields: ["fixed_income", ["ust:3mo", "ust:2", "ust:10", "ust:30", "spr:ig", "spr:hy"]], commodities: ["commodities", null],
  currencies: ["fx", ["fx:eurusd", "fx:gbpusd", "fx:usdjpy", "fx:usdcny", "fx:broad_usd"]], volatility: ["volatility", null] };

function Foot({ to, label }) {
  return <div className="border-t border-mq-line pt-1.5 text-[10px] text-mq-muted">{label} · <Link to={to} className="text-mq-accent hover:underline">Open</Link></div>;
}

function GroupBody({ id }) {
  const { api } = useWorkspace();
  const [group, ids] = GROUP[id];
  const { data, isError } = useQuery({ queryKey: ["markets", "overview"], queryFn: async () => (await api.get("/markets/overview")).data });
  if (isError) return <p className="text-xs text-mq-neg">Could not load market data.</p>;
  const rows = (data?.items || []).filter((r) => r.group === group && (!ids || ids.includes(r.id)));
  return <div className="flex flex-1 flex-col justify-between gap-2" data-testid={`widget-body-${id}`}><InstrumentTable rows={rows} compact /><Foot to="/markets" label="Stored end-of-day data; status per row" /></div>;
}

function SectorsBody() {
  const { api, locale } = useWorkspace();
  const { data } = useQuery({ queryKey: ["sectors", "1M"], queryFn: async () => (await api.get("/sectors", { params: { period: "1M" } })).data });
  const rows = [...(data?.rows || [])].sort((a, b) => (a.rank ?? 99) - (b.rank ?? 99));
  return (
    <div className="flex flex-1 flex-col justify-between gap-2" data-testid="widget-body-sector_performance">
      {!rows.length ? <p className="text-xs text-mq-muted">No sector data collected yet.</p> : (
        <ul className="grid grid-cols-2 gap-x-4 gap-y-0.5 text-xs">{rows.map((r) => (
          <li key={r.id} className="flex justify-between"><span>{r.rank}. {r.sector} <span className="text-[10px] text-mq-muted">({r.symbol})</span></span>
            <span className={`mq-num ${r.return_pct > 0 ? "text-mq-pos" : "text-mq-neg"}`}>{r.return_pct == null ? "n/a" : `${formatNumber(r.return_pct, locale, 2)}%`}</span></li>))}</ul>)}
      {rows.some((r) => r.series_notes?.length) && <p className="text-[10px] text-mq-warn" data-testid="sector-widget-note">Some sector histories have unverified price discontinuities — see Sectors.</p>}
      <Foot to="/sectors" label={`1M price return · US sector ETF proxies · as of ${data?.as_of || "—"}`} />
    </div>
  );
}

function ReleasesBody() {
  const d = new Date();
  const start = d.toISOString().slice(0, 10);
  d.setDate(d.getDate() + 14);
  const { data } = useCalendar({ start, end: d.toISOString().slice(0, 10) });
  return (
    <div className="flex flex-1 flex-col justify-between gap-2" data-testid="widget-body-economic_releases">
      {!data?.items?.length ? <p className="text-xs text-mq-muted">No scheduled releases collected for the next 14 days.</p> : (
        <ul className="space-y-0.5 text-xs">{data.items.slice(0, 8).map((e) => <li key={e.id} className="flex justify-between gap-2"><span className="truncate">{e.name}</span><span className="mq-num shrink-0 text-mq-muted">{e.date} · {e.importance}</span></li>)}</ul>)}
      <Foot to="/calendar" label="FRED release calendar (dates only) · consensus unavailable" />
    </div>
  );
}

export function MarketWidgetBody({ id }) {
  if (GROUP[id]) return <GroupBody id={id} />;
  if (id === "sector_performance") return <SectorsBody />;
  if (id === "market_charts") return <div className="flex-1" data-testid="widget-body-market_charts"><HistoryChart ids={["idx:spx", "idx:sxxp", "idx:n225"]} available={["1M", "3M", "6M", "YTD", "1Y"]} defaultPeriod="YTD" testId="overview-chart" /></div>;
  return <ReleasesBody />;
}
