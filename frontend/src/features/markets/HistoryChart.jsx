import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { CartesianGrid, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { useWorkspace } from "@/context/WorkspaceContext";

const PERIODS = ["1D", "1W", "1M", "3M", "6M", "YTD", "1Y", "3Y", "5Y"];
export const COLORS = ["#3b82f6", "#f59e0b", "#10b981", "#ef4444", "#a855f7", "#06b6d4", "#84cc16", "#f97316"];

export function LineSeries({ data, keys, names, unit, height = 260 }) {
  return (
    <ResponsiveContainer width="100%" height={height}>
      <LineChart data={data} margin={{ top: 8, right: 12, left: 0, bottom: 0 }}>
        <CartesianGrid stroke="currentColor" strokeOpacity={0.08} />
        <XAxis dataKey="date" tick={{ fontSize: 10 }} minTickGap={40} stroke="currentColor" strokeOpacity={0.4} />
        <YAxis tick={{ fontSize: 10 }} domain={["auto", "auto"]} width={56} stroke="currentColor" strokeOpacity={0.4} unit={unit} />
        <Tooltip contentStyle={{ fontSize: 11, background: "var(--mq-panel, #111)", border: "1px solid rgba(127,127,127,.3)" }} />
        {keys.length > 1 && <Legend wrapperStyle={{ fontSize: 10 }} />}
        {keys.map((k, i) => <Line key={k} dataKey={k} name={names?.[k] || k} dot={false} strokeWidth={1.5} stroke={COLORS[i % COLORS.length]} isAnimationActive={false} connectNulls={false} />)}
      </LineChart>
    </ResponsiveContainer>
  );
}

export function HistoryChart({ ids, available = PERIODS, defaultPeriod = "1Y", allowNormalize = true, testId = "history-chart" }) {
  const { api } = useWorkspace();
  const [period, setPeriod] = useState(available.includes(defaultPeriod) ? defaultPeriod : available[available.length - 1] || "1M");
  const [mode, setMode] = useState(ids.length > 1 ? "normalized" : "price");
  const effMode = ids.length > 1 && allowNormalize ? mode : "price";
  const { data, isLoading, isError } = useQuery({
    queryKey: ["markets", "history", ids.join(","), period, effMode], enabled: ids.length > 0,
    queryFn: async () => (await api.get("/markets/history", { params: { ids: ids.join(","), period, mode: effMode } })).data,
  });
  let rows = [], keys = [], names = {};
  if (data && !data.error) {
    const insts = Object.entries(data.instruments).filter(([, v]) => v.available);
    keys = insts.map(([k]) => k);
    names = Object.fromEntries(insts.map(([k, v]) => [k, v.meta.name]));
    if (effMode === "normalized" && data.aligned) {
      rows = data.aligned.dates.map((d, i) => ({ date: d, ...Object.fromEntries(Object.entries(data.aligned.series).map(([k, v]) => [k, Number(v[i].toFixed(2))])) }));
    } else {
      const map = {};
      insts.forEach(([k, v]) => v.series.forEach(([d, val]) => { (map[d] ||= { date: d })[k] = val; }));
      rows = Object.values(map).sort((a, b) => (a.date < b.date ? -1 : 1));
    }
  }
  const missing = data ? Object.values(data.instruments).filter((v) => !v.available) : [];
  return (
    <div className="space-y-2" data-testid={testId}>
      <div className="flex flex-wrap items-center gap-1">
        {PERIODS.map((p) => (
          <button key={p} type="button" disabled={!available.includes(p)} onClick={() => setPeriod(p)} data-testid={`${testId}-period-${p}`}
            title={available.includes(p) ? "" : "Not enough stored history for this period"}
            className={`h-6 rounded-[3px] px-2 font-mono text-[10px] transition-colors disabled:cursor-not-allowed disabled:opacity-30 ${period === p ? "bg-mq-accent text-white" : "text-mq-muted hover:bg-mq-hover"}`}>{p}</button>
        ))}
        {ids.length > 1 && allowNormalize && (
          <span className="ml-2 flex gap-1">{["normalized", "price"].map((m) => (
            <button key={m} type="button" onClick={() => setMode(m)} data-testid={`${testId}-mode-${m}`}
              className={`h-6 rounded-[3px] px-2 text-[10px] ${mode === m ? "bg-mq-hover text-mq-text" : "text-mq-muted"}`}>{m === "normalized" ? "Rebased to 100" : "Levels"}</button>))}</span>
        )}
      </div>
      {isLoading && <div className="h-[260px] animate-pulse rounded-[3px] bg-mq-hover" />}
      {isError && <p className="text-xs text-mq-neg">Could not load history.</p>}
      {data?.error && <p className="text-xs text-mq-warn" data-testid={`${testId}-error`}>{data.error}</p>}
      {rows.length > 1 ? <LineSeries data={rows} keys={keys} names={names} /> : data && !data.error && <p className="text-xs text-mq-muted" data-testid={`${testId}-empty`}>No stored observations for this period.</p>}
      <div className="space-y-0.5 text-[10px] text-mq-muted">
        <p>End-of-day observations only — no intraday history. {effMode === "normalized" ? "Price returns rebased to 100 on the first common date." : "Values as stored (adjusted close for EODHD ETFs)."} Not total return unless the index methodology says so.</p>
        {data?.warnings?.map((w) => <p key={w} className="text-mq-warn">{w}</p>)}
        {missing.map((m) => <p key={m.meta.id}>{m.meta.name}: {m.reason}</p>)}
      </div>
    </div>
  );
}
