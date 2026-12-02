import { useEffect, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useSearchParams } from "react-router-dom";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { useWorkspace } from "@/context/WorkspaceContext";
import { errorMessage } from "@/lib/api";
import { formatNumber } from "@/lib/format";
import { HistoryChart } from "@/features/markets/HistoryChart";
import { PageHead, Tabs } from "@/features/markets/MarketsPage";
import { AssetProfile, big } from "@/features/research/AssetProfile";

function Search({ onOpen, onCompare }) {
  const { api } = useWorkspace();
  const qc = useQueryClient();
  const [q, setQ] = useState("");
  const [dq, setDq] = useState("");
  const [cls, setCls] = useState("");
  useEffect(() => { const t = setTimeout(() => setDq(q), 300); return () => clearTimeout(t); }, [q]);
  const { data } = useQuery({ queryKey: ["asset-search", dq, cls], queryFn: async () => (await api.get("/assets/search", { params: { q: dq, asset_class: cls || undefined } })).data });
  const load = async () => {
    try { const { data: r } = await api.post("/assets/directory/refresh", null, { timeout: 120000 }); toast.success(`Directory: ${r.instruments} instruments`); qc.invalidateQueries({ queryKey: ["asset-search"] }); }
    catch (err) { toast.error(errorMessage(err)); }
  };
  return (
    <div className="space-y-2">
      <div className="flex flex-wrap items-center gap-2">
        <Input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search name or ticker (e.g. Apple, MSFT, SPY)" className="h-8 w-80 bg-mq-input text-xs" data-testid="asset-search-input" />
        {[["", "All"], ["equity", "Equities"], ["etf", "ETFs"]].map(([k, l]) => <button key={k} type="button" onClick={() => setCls(k)} data-testid={`asset-class-${k || "all"}`} className={`h-7 rounded-[3px] px-2 text-xs ${cls === k ? "bg-mq-accent text-white" : "text-mq-muted hover:bg-mq-hover"}`}>{l}</button>)}
        <Button size="sm" variant="ghost" className="h-8 text-xs" onClick={load} data-testid="asset-directory-refresh">Refresh directory</Button>
        <span className="text-[10px] text-mq-muted">{data?.directory_size ?? 0} instruments cached (SEC + Finnhub US directory) · {data?.note}</span>
      </div>
      <table className="w-full text-xs" data-testid="asset-results"><tbody>{(data?.items || []).map((r) => (
        <tr key={r.id} className="border-t border-mq-line/60 hover:bg-mq-hover">
          <td className="py-1"><button type="button" className="text-left hover:text-mq-accent" onClick={() => onOpen(r.id)} data-testid={`asset-result-${r.id}`}>{r.name}</button></td>
          <td className="font-mono">{r.ticker}</td><td>{r.asset_class}{r.benchmark ? " · benchmark" : ""}</td><td>{r.exchange || "—"}</td><td>{r.sector || ""}</td>
          <td><button type="button" className="text-[10px] text-mq-accent" onClick={() => onCompare(r.id)} data-testid={`asset-compare-add-${r.id}`}>+ compare</button></td></tr>))}</tbody></table>
    </div>
  );
}

function Compare({ ids, setIds }) {
  const { api, locale } = useWorkspace();
  const { data } = useQuery({ queryKey: ["compare", ids.join(",")], enabled: ids.length > 0, queryFn: async () => Promise.all(ids.map(async (i) => (await api.get(`/assets/${i}`)).data)) });
  if (!ids.length) return <p className="text-xs text-mq-muted">Add up to four instruments from search results (“+ compare”).</p>;
  const rows = [["Asset class", (d) => d.instrument.group], ["Latest close", (d) => d.market.value != null ? `${formatNumber(d.market.value, locale, 2)} (${d.market.last_date})` : "—"],
    ["1Y price return", (d) => d.market.changes?.["1Y"]?.pct != null ? `${formatNumber(d.market.changes["1Y"].pct, locale, 1)}%` : "n/a"],
    ["Market cap", (d) => big(d.valuation?.market_cap, locale)], ["P/E", (d) => d.valuation?.pe != null ? (typeof d.valuation.pe === "string" ? d.valuation.pe : formatNumber(d.valuation.pe, locale, 1)) : "n/a"],
    ["Fiscal year", (d) => d.valuation?.fiscal_period || "n/a"]];
  const last = (d, k) => { const r = d.ratios_annual; if (!r) return "n/a"; const v = r[Object.keys(r).pop()][k]; return v == null ? "n/a" : typeof v === "string" ? v : `${formatNumber(v, locale, 1)}%`; };
  ["operating_margin", "net_margin", "revenue_growth", "roe"].forEach((k) => rows.push([k.replace("_", " "), (d) => last(d, k)]));
  return (
    <div className="space-y-3" data-testid="asset-compare">
      <table className="w-full text-xs"><thead><tr><th />{(data || []).map((d, n) => <th key={ids[n]} className="text-right">{d.instrument.symbol} <button type="button" className="text-mq-neg" onClick={() => setIds(ids.filter((x) => x !== ids[n]))}>×</button></th>)}</tr></thead>
        <tbody>{rows.map(([l, f]) => <tr key={l} className="border-t border-mq-line/60"><td className="py-0.5 capitalize">{l}</td>{(data || []).map((d, n) => <td key={ids[n]} className="mq-num text-right">{f(d)}</td>)}</tr>)}</tbody></table>
      <p className="text-[10px] text-mq-muted">Not a ranking or recommendation. Fundamentals use each company's own latest fiscal year (fiscal year ends may differ); n/a = missing or not comparable.</p>
      <HistoryChart key={ids.join(",")} ids={ids} available={["1M", "3M", "6M", "YTD", "1Y"]} defaultPeriod="3M" testId="compare-chart" />
    </div>
  );
}

function Bond() {
  const { api, locale } = useWorkspace();
  const [f, setF] = useState({ face: 1000, coupon_rate_pct: 5, frequency: 2, years_to_maturity: 10, ytm_pct: 5, price: "" });
  const [res, setRes] = useState(null);
  const run = async () => {
    const body = { ...f, price: f.price === "" ? null : Number(f.price), ytm_pct: f.price === "" ? Number(f.ytm_pct) : null };
    try { setRes((await api.post("/bonds/analyze", body)).data); } catch (err) { toast.error(errorMessage(err)); }
  };
  const n = (v, d = 4) => formatNumber(v, locale, d);
  return (
    <div className="space-y-3" data-testid="bond-calculator">
      <div className="grid gap-2 sm:grid-cols-6">{Object.keys(f).map((k) => <label key={k} className="text-[10px] text-mq-muted">{k}{k === "price" ? " (leave blank to price from yield)" : ""}
        <Input value={f[k]} onChange={(e) => setF((x) => ({ ...x, [k]: e.target.value }))} className="mq-num mt-0.5 h-8 bg-mq-input text-xs" data-testid={`bond-${k}`} /></label>)}</div>
      <Button size="sm" className="h-8 text-xs" onClick={run} data-testid="bond-run">Calculate</Button>
      {res && (
        <div className="space-y-2 text-xs" data-testid="bond-results">
          <p className="mq-num">Price {n(res.price)} · YTM {n(res.ytm_pct)}% · current yield {n(res.current_yield_pct)}% · Macaulay {n(res.macaulay_duration)}y · modified {n(res.modified_duration)} · convexity {n(res.convexity, 2)} · DV01 {n(res.dv01)}</p>
          {res.benchmark && <p>vs {res.benchmark.tenor} Treasury {n(res.benchmark.yield_pct, 2)}% ({res.benchmark.date}): <b className="mq-num">{n(res.benchmark.spread_bp, 1)} bp</b> — {res.benchmark.note}</p>}
          <table className="w-64"><thead className="text-[10px] text-mq-muted"><tr><th className="text-left">Δ yield</th><th className="text-right">Repriced</th><th className="text-right">Dur+conv est.</th></tr></thead>
            <tbody>{res.sensitivity.map((s) => <tr key={s.shift_bp}><td>{s.shift_bp} bp</td><td className="mq-num text-right">{n(s.price, 2)}</td><td className="mq-num text-right">{n(s.duration_convexity_estimate, 2)}</td></tr>)}</tbody></table>
          <p className="text-[10px] text-mq-muted">{res.label}. {res.assumptions} Cash flows: {res.cash_flows.length} payments.</p>
        </div>
      )}
    </div>
  );
}

export default function AssetExplorerPage() {
  const [params, setParams] = useSearchParams();
  const [tab, setTab] = useState("search");
  const [cmp, setCmp] = useState([]);
  const id = params.get("id");
  return (
    <div className="space-y-3" data-testid="assets-view">
      <PageHead eyebrow="Research · Asset Explorer" title="Asset Explorer" note="Search the cached US instrument directory; detailed data loads only when you press Load data. Research and education only — no recommendations." />
      {id ? (<><Button size="sm" variant="ghost" className="h-7 text-xs" onClick={() => setParams({})} data-testid="asset-back">← Back to search</Button><AssetProfile id={id} /></>) : (
        <>
          <Tabs tabs={[["search", "Search"], ["compare", `Compare (${cmp.length}/4)`], ["bond", "Bond calculator"]]} value={tab} onChange={setTab} testId="explorer-tab" />
          <section className="mq-panel p-3">
            {tab === "search" && <Search onOpen={(i) => setParams({ id: i })} onCompare={(i) => setCmp((c) => (c.includes(i) || c.length >= 4 ? c : [...c, i]))} />}
            {tab === "compare" && <Compare ids={cmp} setIds={setCmp} />}
            {tab === "bond" && <Bond />}
          </section>
        </>
      )}
    </div>
  );
}
