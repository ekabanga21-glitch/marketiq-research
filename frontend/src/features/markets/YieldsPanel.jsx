import { useQuery } from "@tanstack/react-query";
import { CartesianGrid, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { Skeleton } from "@/components/ui/skeleton";
import { useWorkspace } from "@/context/WorkspaceContext";
import { formatNumber } from "@/lib/format";
import { COLORS, LineSeries } from "@/features/markets/HistoryChart";
import { InstrumentTable } from "@/features/markets/InstrumentTable";

export function YieldsPanel() {
  const { api, locale } = useWorkspace();
  const { data, isLoading } = useQuery({ queryKey: ["macro", "yields"], queryFn: async () => (await api.get("/macro/yields")).data });
  if (isLoading) return <Skeleton className="h-64" />;
  if (!data?.latest?.points) return <p className="mq-panel p-4 text-xs text-mq-muted" data-testid="yields-empty">No Treasury curve collected yet.</p>;
  const curves = [["latest", data.latest], ...Object.entries(data.comparisons)];
  const chart = data.latest.points.map((p, i) => ({ tenor: p.label, ...Object.fromEntries(curves.map(([k, c]) => [`${k} (${c.date})`, c.points[i].yield])) }));
  const keys = curves.map(([k, c]) => `${k} (${c.date})`);
  const sp = data.spreads;
  const spChart = (sp["10y2y"].series || []).map(([d, v]) => ({ date: d, "10Y−2Y": v, "10Y−3M": Object.fromEntries(sp["10y3m"].series)[d] ?? null }));
  return (
    <div className="grid gap-3 xl:grid-cols-2" data-testid="yields-panel">
      <section className="mq-panel p-3">
        <p className="text-sm font-medium">US Treasury yield curve</p>
        <p className="text-[10px] text-mq-muted">{data.source}. Each curve uses one date on which all tenors were observed — no interpolation.</p>
        <ResponsiveContainer width="100%" height={260}>
          <LineChart data={chart} margin={{ top: 8, right: 12, left: 0, bottom: 0 }}>
            <CartesianGrid stroke="currentColor" strokeOpacity={0.08} /><XAxis dataKey="tenor" tick={{ fontSize: 10 }} /><YAxis tick={{ fontSize: 10 }} unit="%" domain={["auto", "auto"]} width={48} />
            <Tooltip contentStyle={{ fontSize: 11 }} /><Legend wrapperStyle={{ fontSize: 10 }} />
            {keys.map((k, i) => <Line key={k} dataKey={k} stroke={COLORS[i]} dot strokeWidth={i === 0 ? 2 : 1} isAnimationActive={false} />)}
          </LineChart>
        </ResponsiveContainer>
        <table className="mt-2 w-full text-xs" data-testid="yields-table">
          <thead className="text-[10px] uppercase text-mq-muted"><tr><th className="text-left">Tenor</th><th className="text-right">{data.latest.date}</th>
            {Object.keys(data.comparisons).map((k) => <th key={k} className="text-right">Δ vs {k}</th>)}</tr></thead>
          <tbody>{data.latest.points.map((p) => (
            <tr key={p.id} className="border-t border-mq-line/60"><td>{p.label}</td><td className="mq-num text-right">{formatNumber(p.yield, locale, 2)}%</td>
              {Object.entries(data.comparisons).map(([k, c]) => { const v = c.changes_bp[p.id]; return <td key={k} className={`mq-num text-right ${v > 0 ? "text-mq-pos" : v < 0 ? "text-mq-neg" : ""}`}>{v > 0 ? "+" : ""}{formatNumber(v, locale, 1)} bp</td>; })}</tr>))}</tbody>
        </table>
      </section>
      <section className="mq-panel space-y-2 p-3">
        <p className="text-sm font-medium">Curve spreads</p>
        <p className="text-xs" data-testid="yields-spreads">10Y−2Y: <b className="mq-num">{sp["10y2y"].latest ? `${formatNumber(sp["10y2y"].latest[1] * 100, locale, 0)} bp` : "n/a"}</b> ({sp["10y2y"].latest?.[0]}) · 10Y−3M: <b className="mq-num">{sp["10y3m"].latest ? `${formatNumber(sp["10y3m"].latest[1] * 100, locale, 0)} bp` : "n/a"}</b> ({sp["10y3m"].latest?.[0]})</p>
        {spChart.length > 1 && <LineSeries data={spChart} keys={["10Y−2Y", "10Y−3M"]} unit="pp" height={200} />}
        <p className="text-[10px] text-mq-muted">{sp["10y2y"].method} Positive = upward-sloping (steeper) curve; negative = inverted.</p>
        <p className="pt-2 text-sm font-medium">Real yields, breakevens and credit spreads</p>
        <InstrumentTable rows={data.credit} compact />
      </section>
    </div>
  );
}
