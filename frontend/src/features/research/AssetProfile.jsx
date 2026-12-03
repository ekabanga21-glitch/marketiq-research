import { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { RefreshCw } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Skeleton } from "@/components/ui/skeleton";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { DataBadge } from "@/components/data/DataBadge";
import { useWorkspace } from "@/context/WorkspaceContext";
import { errorMessage } from "@/lib/api";
import { formatNumber, formatTimestamp } from "@/lib/format";
import { HistoryChart } from "@/features/markets/HistoryChart";
import { Link } from "react-router-dom";
import { Tabs } from "@/features/markets/MarketsPage";
import { AddToResearch } from "@/features/notebook/AddToResearch";
import { Financials, RatiosTable, ValuationTable } from "@/features/research/FinancialTables";

const big = (v, locale) => (v == null ? "—" : typeof v === "string" ? v : Math.abs(v) >= 1e9 ? `${formatNumber(v / 1e9, locale, 2)}B` : Math.abs(v) >= 1e6 ? `${formatNumber(v / 1e6, locale, 2)}M` : formatNumber(v, locale, 2));
export { big };

function Field({ k, v }) {
  return <div className="text-xs"><p className="mq-eyebrow">{k}</p><p className="text-mq-text">{v ?? <span className="text-mq-muted">Unavailable</span>}</p></div>;
}

function AddToWatchlist({ id }) {
  const { api } = useWorkspace();
  const qc = useQueryClient();
  const { data } = useQuery({ queryKey: ["watchlists"], queryFn: async () => (await api.get("/watchlists")).data });
  const add = async (wid) => {
    try { await api.post(`/watchlists/${wid}/items`, { instrument_id: id }); toast.success("Added to watchlist"); qc.invalidateQueries({ queryKey: ["watchlists"] }); qc.invalidateQueries({ queryKey: ["asset", id] }); }
    catch (err) { toast.error(errorMessage(err)); }
  };
  if (!data?.items?.length) return <span className="text-[11px] text-mq-muted">Create a watchlist to add this asset.</span>;
  return (
    <Select onValueChange={add}>
      <SelectTrigger className="h-8 w-44 bg-mq-input text-xs" data-testid="asset-add-watchlist"><SelectValue placeholder="Add to watchlist" /></SelectTrigger>
      <SelectContent>{data.items.map((w) => <SelectItem key={w.id} value={w.id}>{w.name}</SelectItem>)}</SelectContent>
    </Select>
  );
}

function EtfData({ id, rows }) {
  const { api } = useWorkspace();
  const qc = useQueryClient();
  const [f, setF] = useState({ field: "expense_ratio_pct", value: "", source_name: "", source_url: "", effective_date: "", definition: "" });
  const save = async () => {
    try { await api.post(`/assets/${id}/etf-data`, f); toast.success("Saved (owner-entered)"); qc.invalidateQueries({ queryKey: ["asset", id] }); }
    catch (err) { toast.error(errorMessage(err)); }
  };
  return (
    <div className="space-y-2" data-testid="etf-manual">
      <p className="text-[11px] text-mq-muted">ETF profile, holdings and exposures are not available from the configured providers (Finnhub ETF endpoints → 403). Enter verified issuer factsheet values below; they are labelled Owner-entered with source and effective date.</p>
      <div className="grid gap-2 sm:grid-cols-3">
        {Object.keys(f).map((k) => <Input key={k} placeholder={k} value={f[k]} onChange={(e) => setF((x) => ({ ...x, [k]: e.target.value }))} className="h-8 bg-mq-input text-xs" data-testid={`etf-input-${k}`} />)}
      </div>
      <Button size="sm" className="h-8 text-xs" onClick={save} data-testid="etf-save">Save verified value</Button>
      <table className="w-full text-xs"><tbody>{rows.map((r) => (
        <tr key={r.id} className="border-t border-mq-line/60"><td className="py-1">{r.field}</td><td className="mq-num">{String(r.value)}</td>
          <td className="text-[10px] text-mq-muted">Owner-entered · {r.source_name} · effective {r.effective_date} · <a href={r.source_url} target="_blank" rel="noopener noreferrer" className="text-mq-accent">source</a></td></tr>))}</tbody></table>
    </div>
  );
}

function Assumptions({ id, rows }) {
  const { api } = useWorkspace();
  const qc = useQueryClient();
  const [f, setF] = useState({ metric: "", period: "", value: "", unit: "", rationale: "" });
  const save = async () => {
    try { await api.post(`/assets/${id}/assumptions`, { ...f, value: Number(f.value) }); toast.success("Assumption saved"); qc.invalidateQueries({ queryKey: ["asset", id] }); }
    catch (err) { toast.error(errorMessage(err)); }
  };
  return (
    <div className="space-y-2" data-testid="asset-assumptions">
      <p className="mq-eyebrow">Owner research assumptions (not analyst consensus)</p>
      <div className="grid gap-2 sm:grid-cols-5">{Object.keys(f).map((k) => <Input key={k} placeholder={k} value={f[k]} onChange={(e) => setF((x) => ({ ...x, [k]: e.target.value }))} className="h-8 bg-mq-input text-xs" data-testid={`assumption-${k}`} />)}</div>
      <Button size="sm" variant="secondary" className="h-8 text-xs" onClick={save} data-testid="assumption-save">Save assumption</Button>
      {rows.map((a) => <p key={a.id} className="text-xs">{a.metric} {a.period}: <b className="mq-num">{a.value}</b> {a.unit} <span className="text-mq-muted">— {a.rationale}</span></p>)}
    </div>
  );
}

export function AssetProfile({ id }) {
  const { api, timeZone, locale } = useWorkspace();
  const qc = useQueryClient();
  const [tab, setTab] = useState("overview");
  const [busy, setBusy] = useState(false);
  const { data, isLoading, isError, error } = useQuery({ queryKey: ["asset", id], queryFn: async () => (await api.get(`/assets/${id}`)).data });
  if (isLoading) return <Skeleton className="h-72" />;
  if (isError) return <p className="mq-panel p-4 text-sm text-mq-neg">{errorMessage(error)}</p>;
  const { instrument: i, market: m, research: r } = data;
  const isEtf = i.group === "etf" || i.asset_class === "etf" || i.kind === "etf";
  const refresh = async () => {
    setBusy(true);
    try { const { data: res } = await api.post(`/assets/${id}/refresh`, null, { timeout: 120000 }); toast.success(`Loaded: ${res.done.join(", ") || "nothing"}`);
      Object.entries(res.errors).forEach(([k, v]) => toast.warning(`${k}: ${v}`)); qc.invalidateQueries({ queryKey: ["asset", id] }); }
    catch (err) { toast.error(errorMessage(err)); } finally { setBusy(false); }
  };
  const tabs = [["overview", "Overview"], ...(isEtf ? [["etf", "ETF data"]] : [["financials", "Financial statements"], ["ratios", "Ratios & valuation"]]),
    ["performance", "Performance"], ["consensus", "Consensus & catalysts"], ["news", "News"], ["filings", "Filings"], ["notes", "Assumptions"]];
  const p = r.profile || {};
  return (
    <div className="space-y-3" data-testid="asset-profile">
      <div className="mq-panel flex flex-wrap items-start justify-between gap-3 p-3">
        <div>
          <p className="mq-eyebrow">{isEtf ? "ETF" : i.group} · {i.exchange || "—"} · {i.country || "—"}</p>
          <h2 className="text-lg font-semibold" data-testid="asset-name">{i.name} <span className="font-mono text-sm text-mq-muted">{i.symbol}</span></h2>
          <p className="mq-num text-sm" data-testid="asset-price">{m.quote ? `${formatNumber(m.quote.price, locale, 2)} ${i.currency} · intraday (Finnhub, ${formatTimestamp(m.quote.as_of, timeZone, locale)})` : m.value != null ? `${formatNumber(m.value, locale, 2)} · close ${m.last_date} (${m.source})` : "No stored price"} <DataBadge status={m.quote ? "delayed" : m.status} testId="asset-price-status" /></p>
          <p className="text-[10px] text-mq-muted">Last refreshed {r.refreshed_at ? formatTimestamp(r.refreshed_at, timeZone, locale) : "never"} · in watchlists: {data.watchlists.map((w) => w.name).join(", ") || "none"}</p>
        </div>
        <div className="flex flex-wrap items-center gap-2"><AddToWatchlist id={id} />
          <AddToResearch refType="asset" refId={id} label="Add asset to research" testId="asset-research" />
          {m.last_date && <AddToResearch refType="market" refId={`${id}|${m.last_date}`} label="Add latest close" testId="asset-close-research" />}
          <Button size="sm" className="h-8 text-xs" onClick={refresh} disabled={busy} data-testid="asset-refresh"><RefreshCw className="mr-1.5 h-3.5 w-3.5" />{busy ? "Loading…" : r.refreshed_at ? "Refresh data" : "Load data"}</Button></div>
      </div>
      <Tabs tabs={tabs} value={tab} onChange={setTab} testId="asset-tab" />
      <section className="mq-panel p-3">
        {tab === "overview" && (
          <div className="grid gap-3 sm:grid-cols-4" data-testid="asset-overview">
            <Field k="Sector / industry (Finnhub / SEC SIC)" v={[p.finnhubIndustry, r.company?.sic_description].filter(Boolean).join(" · ") || null} />
            <Field k="Headquarters" v={r.company?.business_address ? `${r.company.business_address.city}, ${r.company.business_address.stateOrCountry}` : p.country} />
            <Field k="Fiscal year end (MMDD)" v={r.company?.fiscal_year_end} /><Field k="Reporting currency" v={p.currency} />
            <Field k="Market cap (Finnhub, USD M)" v={p.marketCapitalization ? formatNumber(p.marketCapitalization, locale, 0) : null} />
            <Field k="Shares outstanding (SEC cover)" v={r.shares_outstanding ? `${big(r.shares_outstanding.value, locale)} as of ${r.shares_outstanding.as_of}` : null} />
            <Field k="Website" v={p.weburl || r.company?.website} /><Field k="IPO" v={p.ipo} />
            <p className="text-[10px] text-mq-muted sm:col-span-4">Business descriptions are not provided by the configured free sources. Sources: SEC EDGAR submissions, Finnhub profile.</p>
          </div>
        )}
        {tab === "financials" && <Financials r={r} />}
        {tab === "ratios" && <div className="space-y-4"><ValuationTable v={data.valuation} industry={data.industry_type} /><RatiosTable ratios={data.ratios_annual} industry={data.industry_type} /></div>}
        {tab === "etf" && <EtfData id={id} rows={data.etf_manual} />}
        {tab === "performance" && (m.periods_available.length ? <HistoryChart ids={[id]} available={m.periods_available} /> : <p className="text-xs text-mq-muted">No stored price history — press Load data.</p>)}
        {tab === "consensus" && (
          <div className="space-y-3 text-xs" data-testid="asset-consensus">
            <p className="mq-eyebrow">EPS: reported actual vs Finnhub consensus estimate (Finnhub definition — may be adjusted EPS, not GAAP)</p>
            {r.earnings?.length ? <table className="w-full"><thead className="text-[10px] uppercase text-mq-muted"><tr><th className="text-left">Period</th><th className="text-right">Estimate</th><th className="text-right">Actual</th><th className="text-right">Surprise</th></tr></thead>
              <tbody>{r.earnings.map((e) => <tr key={e.period} className="border-t border-mq-line/60"><td>{e.period} (Q{e.quarter} FY{e.year})</td><td className="mq-num text-right">{e.estimate}</td><td className="mq-num text-right">{e.actual}</td><td className="mq-num text-right">{e.surprise != null ? `${formatNumber(e.surprise, locale, 3)} (${formatNumber(e.surprisePercent, locale, 1)}%)` : "—"}</td></tr>)}</tbody></table>
              : <p className="text-mq-muted">Unavailable — press Load data.</p>}
            <p className="mq-eyebrow">Upcoming earnings (Finnhub calendar — estimated date unless the company confirms)</p>
            {r.earnings_calendar?.length ? r.earnings_calendar.map((c) => <p key={c.date}>{c.date} · Q{c.quarter} FY{c.year} · EPS est. {c.epsEstimate ?? "n/a"} · revenue est. {big(c.revenueEstimate, locale)}{c.epsActual != null ? ` · actual ${c.epsActual}` : ""}</p>) : <p className="text-mq-muted">No upcoming date from provider.</p>}
            <p className="text-[10px] text-mq-muted">{data.consensus_status.unavailable}. Dividends, splits and corporate actions: unavailable on current plans.</p>
          </div>
        )}
        {tab === "news" && (data.news.length ? <ul className="space-y-1 text-xs" data-testid="asset-news">{data.news.map((a) => <li key={a.id}><a href={a.url} target="_blank" rel="noopener noreferrer" className="hover:text-mq-accent">{a.headline}</a> <span className="text-[10px] text-mq-muted">{a.publisher} · {formatTimestamp(a.published_at, timeZone, locale)}</span></li>)}</ul>
          : <p className="text-xs text-mq-muted">No stored news tagged with {i.symbol}. Company news is collected for watchlist equities every 3 hours.</p>)}
        {tab === "filings" && <Link to={`/filings?id=${id}`} className="mb-2 inline-block text-xs text-mq-accent" data-testid="asset-open-filings">Open filing reader and search</Link>}
        {tab === "filings" && (r.filings?.length ? <table className="w-full text-xs" data-testid="asset-filings"><tbody>{r.filings.map((f) => <tr key={f.accession} className="border-t border-mq-line/60"><td className="py-1">{f.form}</td><td className="mq-num">filed {f.filed}</td><td className="mq-num">period {f.report_date || "—"}</td><td><a href={f.url} target="_blank" rel="noopener noreferrer" className="text-mq-accent">SEC document</a></td></tr>)}</tbody></table>
          : <p className="text-xs text-mq-muted">No SEC filings cached (non-SEC issuer or not loaded).</p>)}
        {tab === "notes" && <Assumptions id={id} rows={data.assumptions} />}
      </section>
    </div>
  );
}
