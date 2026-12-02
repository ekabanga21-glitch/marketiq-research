import { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { RefreshCw } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { useWorkspace } from "@/context/WorkspaceContext";
import { errorMessage } from "@/lib/api";
import { formatTimestamp } from "@/lib/format";
import { InstrumentTable } from "@/features/markets/InstrumentTable";
import { HistoryChart } from "@/features/markets/HistoryChart";

const TABS = [["overview", "Overview"], ["equities", "Equities"], ["fixed_income", "Fixed Income"], ["commodities", "Commodities"], ["fx", "Foreign Exchange"],
  ["volatility", "Volatility"], ["digital", "Digital Assets"]];
const OVERVIEW_IDS = ["idx:spx", "idx:ndx", "idx:sxxp", "idx:n225", "idx:hsi", "ust:2", "ust:10", "spr:hy", "cmd:brent", "cmd:gold", "fx:eurusd", "fx:usdjpy", "fx:broad_usd", "vol:vix", "cry:btc"];

export function CollectButton({ jobs, label = "Collect now" }) {
  const { api } = useWorkspace();
  const qc = useQueryClient();
  const [busy, setBusy] = useState(false);
  const run = async () => {
    setBusy(true);
    try {
      await api.post("/markets/collect", { jobs, force: true });
      toast.success("Collection started — data refreshes within a minute or two (quota-limited providers rotate)");
      setTimeout(() => qc.invalidateQueries(), 30000);
    } catch (err) { toast.error(errorMessage(err)); } finally { setBusy(false); }
  };
  return <Button size="sm" className="h-8 text-xs" onClick={run} disabled={busy} data-testid="markets-collect-button"><RefreshCw className="mr-1.5 h-3.5 w-3.5" />{label}</Button>;
}

export function PageHead({ eyebrow, title, children, note }) {
  return (
    <div className="flex flex-wrap items-end justify-between gap-3">
      <div>
        <p className="mq-eyebrow">{eyebrow}</p>
        <h1 className="mt-1 text-xl font-semibold tracking-tight sm:text-2xl">{title}</h1>
        {note && <p className="mt-1 max-w-3xl text-xs text-mq-muted">{note}</p>}
      </div>
      <div className="flex gap-2">{children}</div>
    </div>
  );
}

export function Tabs({ tabs, value, onChange, testId }) {
  return (
    <div className="flex flex-wrap gap-1" role="tablist" data-testid={testId}>
      {tabs.map(([k, l]) => <button key={k} type="button" role="tab" aria-selected={value === k} onClick={() => onChange(k)} data-testid={`${testId}-${k}`}
        className={`h-7 rounded-[3px] px-2.5 text-xs transition-colors ${value === k ? "bg-mq-accent text-white" : "text-mq-muted hover:bg-mq-hover hover:text-mq-text"}`}>{l}</button>)}
    </div>
  );
}

export default function MarketsPage() {
  const { api, timeZone, locale } = useWorkspace();
  const [tab, setTab] = useState("overview");
  const [selected, setSelected] = useState(["idx:spx"]);
  const { data, isLoading, isError } = useQuery({ queryKey: ["markets", "overview"], queryFn: async () => (await api.get("/markets/overview")).data });
  const status = useQuery({ queryKey: ["markets", "status"], queryFn: async () => (await api.get("/markets/status")).data });
  const all = data?.items || [];
  const rows = tab === "overview" ? OVERVIEW_IDS.map((id) => all.find((r) => r.id === id)).filter(Boolean) : all.filter((r) => r.group === tab);
  const toggle = (id) => setSelected((s) => (s.includes(id) ? (s.length > 1 ? s.filter((x) => x !== id) : s) : [...s.slice(-5), id]));
  const sel = all.filter((r) => selected.includes(r.id));
  const avail = sel.length ? sel.reduce((acc, r) => acc.filter((p) => r.periods_available.includes(p)), data.periods) : [];
  const hist = status.data?.jobs?.history;
  return (
    <div className="space-y-3" data-testid="markets-view">
      <PageHead eyebrow="Markets · Global cross-asset" title="Global Markets" note="Curated benchmark universe. End-of-day values from FRED and EODHD; intraday ETF quotes from Finnhub where shown. Proxies are separate instruments, never index levels. Opening this page never calls a provider.">
        <CollectButton jobs={["history", "quotes"]} />
      </PageHead>
      <p className="text-[11px] text-mq-muted" data-testid="markets-last-success">Last successful history collection: {hist?.last_success ? formatTimestamp(hist.last_success, timeZone, locale) : "never"}{hist?.last_error ? ` · last error: ${hist.last_error}` : ""}</p>
      <Tabs tabs={TABS} value={tab} onChange={setTab} testId="markets-tab" />
      {isLoading && <Skeleton className="h-64" />}
      {isError && <p className="mq-panel p-4 text-sm text-mq-neg">Could not load markets.</p>}
      {data && (
        <div className="grid gap-3 xl:grid-cols-5">
          <section className="mq-panel p-3 xl:col-span-3"><InstrumentTable rows={rows} selected={selected} onSelect={toggle} /></section>
          <section className="mq-panel p-3 xl:col-span-2">
            <p className="mb-2 text-xs text-mq-muted">Chart: {sel.map((r) => r.name).join(", ")} <span className="text-[10px]">(click rows to add/remove, up to 6)</span></p>
            <HistoryChart key={selected.join(",")} ids={selected} available={avail} />
          </section>
        </div>
      )}
    </div>
  );
}
