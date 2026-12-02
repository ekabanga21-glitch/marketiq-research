import { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { useWorkspace } from "@/context/WorkspaceContext";
import { errorMessage } from "@/lib/api";
import { formatNumber } from "@/lib/format";
import { LineSeries } from "@/features/markets/HistoryChart";
import { PageHead } from "@/features/markets/MarketsPage";

const EMPTY = { name: "", base_currency: "USD", initial_value: 100000, benchmark_id: "etf:spy.us", cash_weight: 0, positions: [], notes: "" };

function Editor({ value, onSave, onCancel }) {
  const [p, setP] = useState(value);
  const [pos, setPos] = useState(value.positions.map((x) => `${x.instrument_id}=${x.target_weight}`).join("\n"));
  const save = () => {
    const positions = pos.split("\n").map((l) => l.trim()).filter(Boolean).map((l) => { const [id, w] = l.split("="); return { instrument_id: id.trim(), target_weight: Number(w) }; });
    onSave({ ...p, initial_value: Number(p.initial_value), cash_weight: Number(p.cash_weight), benchmark_id: p.benchmark_id || null, positions });
  };
  return (
    <section className="mq-panel space-y-2 p-3" data-testid="portfolio-editor">
      <div className="grid gap-2 sm:grid-cols-5">{["name", "base_currency", "initial_value", "benchmark_id", "cash_weight"].map((k) => <label key={k} className="text-[10px] text-mq-muted">{k}
        <Input value={p[k] ?? ""} onChange={(e) => setP((x) => ({ ...x, [k]: e.target.value }))} className="mt-0.5 h-8 bg-mq-input text-xs" data-testid={`portfolio-${k}`} /></label>)}</div>
      <label className="text-[10px] text-mq-muted">Positions — one per line: instrument id = target weight % (ids from Asset Explorer, e.g. eq:aapl.us=40)
        <textarea value={pos} onChange={(e) => setPos(e.target.value)} rows={5} className="mq-num mt-0.5 w-full rounded-[3px] bg-mq-input p-2 text-xs" data-testid="portfolio-positions" /></label>
      <div className="flex gap-2"><Button size="sm" className="h-8 text-xs" onClick={save} data-testid="portfolio-save">Save</Button><Button size="sm" variant="ghost" className="h-8 text-xs" onClick={onCancel}>Cancel</Button></div>
    </section>
  );
}

function Analytics({ id }) {
  const { api, locale } = useWorkspace();
  const { data } = useQuery({ queryKey: ["portfolio", id], queryFn: async () => (await api.get(`/portfolios/${id}/analytics`)).data });
  const [shock, setShock] = useState({ equity: -20, etf: -15 });
  const [sc, setSc] = useState(null);
  if (!data) return null;
  const n = (v, d = 2) => (v == null ? "n/a" : formatNumber(v, locale, d));
  const perf = data.performance;
  const runScenario = async () => { try { setSc((await api.post(`/portfolios/${id}/scenario`, { shocks_by_asset_class: shock })).data); } catch (err) { toast.error(errorMessage(err)); } };
  return (
    <div className="space-y-3 text-xs" data-testid={`portfolio-analytics-${id}`}>
      <p className={data.complete ? "text-mq-muted" : "text-mq-warn"} data-testid="portfolio-weight-status">Total weight {n(data.total_weight)}% {data.complete ? "(complete)" : "— incomplete allocation; weights are not normalized automatically"}</p>
      <div className="grid gap-3 sm:grid-cols-4">{Object.entries(data.allocation).map(([k, v]) => (
        <div key={k}><p className="mq-eyebrow">{k.replace("_", " ")}</p>{Object.entries(v).map(([a, w]) => <p key={a} className="flex justify-between"><span>{a}</span><span className="mq-num">{n(w)}%</span></p>)}</div>))}</div>
      <p className="text-[10px] text-mq-muted">{data.look_through} Concentration (HHI) {n(data.concentration_hhi, 3)}.</p>
      {data.drift && <p>Drift: {data.drift.map((d) => `${d.instrument_id} ${n(d.deviation_pp)} pp`).join(" · ")}</p>}
      {perf ? (
        <div data-testid="portfolio-performance">
          <p className="mq-eyebrow">{perf.type}{perf.start ? ` · ${perf.start} → ${perf.end}` : ""}</p>
          {perf.dates.length > 0 && <LineSeries data={perf.dates.map((d, i) => ({ date: d, Portfolio: perf.values[i] / perf.values[0] * 100, ...(perf.benchmark_values ? { Benchmark: perf.benchmark_values[i] / perf.benchmark_values[0] * 100 } : {}) }))} keys={perf.benchmark_values ? ["Portfolio", "Benchmark"] : ["Portfolio"]} height={200} />}
          <p className="mq-num">Return {n(perf.risk.cumulative_return_pct)}% · vol {n(perf.risk.annualized_volatility_pct)}% · max DD {n(perf.risk.max_drawdown_pct)}% · Sharpe {n(perf.risk.sharpe)} · beta {n(perf.risk.beta)} · corr {n(perf.risk.correlation)} · TE {n(perf.risk.tracking_error_pct)}% · IR {n(perf.risk.information_ratio)} · {perf.risk.observations} obs</p>
          {perf.risk.risk_note && <p className="text-[11px] text-mq-warn" data-testid="portfolio-risk-note">{perf.risk.risk_note}</p>}
          <p className="text-[10px] text-mq-muted">{perf.method}</p>
          {perf.benchmark_note && <p className="text-[11px] text-mq-warn" data-testid="portfolio-benchmark-note">{perf.benchmark_note}</p>}
        </div>
      ) : <p className="text-mq-warn" data-testid="portfolio-perf-unavailable">Performance: {data.performance_reason}</p>}
      {[...(data.notes || []), ...(data.data_notes || [])].map((x) => <p key={x} className="text-[11px] text-mq-warn" data-testid="portfolio-data-note">{x}</p>)}
      <div className="flex flex-wrap items-center gap-2" data-testid="portfolio-scenario">
        <span className="mq-eyebrow">Hypothetical scenario</span>
        {Object.keys(shock).map((k) => <label key={k} className="text-[10px]">{k} %<Input value={shock[k]} onChange={(e) => setShock((s) => ({ ...s, [k]: Number(e.target.value) }))} className="h-7 w-20 bg-mq-input text-xs" /></label>)}
        <Button size="sm" variant="secondary" className="h-7 text-xs" onClick={runScenario} data-testid="portfolio-scenario-run">Apply</Button>
        {sc && <span className="mq-num">Portfolio effect {n(sc.portfolio_effect_pct)}% — {sc.label}{sc.unassigned.length ? ` Unassigned: ${sc.unassigned.join(", ")}` : ""}</span>}
      </div>
    </div>
  );
}

export default function PortfoliosPage() {
  const { api } = useWorkspace();
  const qc = useQueryClient();
  const { data } = useQuery({ queryKey: ["portfolios"], queryFn: async () => (await api.get("/portfolios")).data });
  const [edit, setEdit] = useState(null);
  const call = async (fn, msg) => { try { await fn(); toast.success(msg); setEdit(null); qc.invalidateQueries({ queryKey: ["portfolios"] }); qc.invalidateQueries({ queryKey: ["portfolio"] }); } catch (err) { toast.error(errorMessage(err)); } };
  return (
    <div className="space-y-3" data-testid="portfolios-view">
      <PageHead eyebrow="Research · Model Portfolios" title="Model Portfolios" note="Hypothetical research and education only — no brokerage connectivity, orders or recommendations. Simulated performance is not actual realized performance.">
        <Button size="sm" className="h-8 text-xs" onClick={() => setEdit(EMPTY)} data-testid="portfolio-new">New model portfolio</Button>
      </PageHead>
      {edit && <Editor value={edit} onCancel={() => setEdit(null)} onSave={(body) => call(() => (edit.id ? api.put(`/portfolios/${edit.id}`, body) : api.post("/portfolios", body)), "Saved")} />}
      {(data?.items || []).map((p) => (
        <section key={p.id} className="mq-panel space-y-2 p-3" data-testid={`portfolio-${p.id}`}>
          <div className="flex flex-wrap items-center justify-between gap-2">
            <p className="text-sm font-semibold">{p.name} <span className="text-[10px] text-mq-muted">{p.base_currency} {p.initial_value.toLocaleString()} · benchmark {p.benchmark_id || "none"} · cash {p.cash_weight}%</span></p>
            <div className="flex gap-1">
              <Button size="sm" variant="ghost" className="h-7 text-xs" onClick={() => setEdit(p)} data-testid={`portfolio-edit-${p.id}`}>Edit</Button>
              <Button size="sm" variant="ghost" className="h-7 text-xs" onClick={() => call(() => api.post(`/portfolios/${p.id}/duplicate`), "Duplicated")} data-testid={`portfolio-duplicate-${p.id}`}>Duplicate</Button>
              <Button size="sm" variant="ghost" className="h-7 text-xs text-mq-neg" onClick={() => window.confirm("Delete this model portfolio?") && call(() => api.delete(`/portfolios/${p.id}`), "Deleted")} data-testid={`portfolio-delete-${p.id}`}>Delete</Button>
            </div>
          </div>
          <p className="text-[11px] text-mq-muted">{p.positions.map((x) => `${x.instrument_id} ${x.target_weight}%`).join(" · ") || "No positions"}</p>
          <Analytics id={p.id} />
        </section>
      ))}
      {data && !data.items.length && !edit && <p className="text-xs text-mq-muted" data-testid="portfolios-empty">No model portfolios yet.</p>}
    </div>
  );
}
