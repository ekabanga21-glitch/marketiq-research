import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Skeleton } from "@/components/ui/skeleton";
import { DataBadge } from "@/components/data/DataBadge";
import { useWorkspace } from "@/context/WorkspaceContext";
import { formatNumber } from "@/lib/format";

export function ForecastsPanel() {
  const { api, locale } = useWorkspace();
  const [indicator, setIndicator] = useState("NGDP_RPCH");
  const { data, isLoading } = useQuery({ queryKey: ["macro", "forecasts", indicator], queryFn: async () => (await api.get("/macro/forecasts", { params: { indicator } })).data });
  if (isLoading) return <Skeleton className="h-64" />;
  const years = [...new Set((data?.rows || []).flatMap((r) => r.values.map((v) => v.year)))].sort().filter((y) => y >= new Date().getFullYear() - 4);
  return (
    <section className="mq-panel space-y-2 p-3" data-testid="forecasts-panel">
      <div className="flex flex-wrap items-center gap-2">
        <Select value={indicator} onValueChange={setIndicator}>
          <SelectTrigger className="h-8 w-60 bg-mq-input text-xs" data-testid="forecasts-indicator"><SelectValue /></SelectTrigger>
          <SelectContent>{Object.entries(data?.indicators || {}).map(([k, l]) => <SelectItem key={k} value={k}>{l}</SelectItem>)}</SelectContent>
        </Select>
        <span className="text-[11px] text-mq-muted">{data?.institution}</span>
      </div>
      {!data?.rows?.length ? <p className="text-xs text-mq-muted" data-testid="forecasts-empty">No forecasts collected yet.</p> : (
        <div className="overflow-x-auto">
          <table className="w-full text-xs" data-testid="forecasts-table">
            <thead className="text-[10px] uppercase text-mq-muted"><tr className="border-b border-mq-line"><th className="py-1.5 text-left">Economy</th>
              {years.map((y) => <th key={y} className="text-right">{y}</th>)}</tr></thead>
            <tbody>{data.rows.map((r) => (
              <tr key={r.country} className="border-b border-mq-line/60" data-testid={`forecast-row-${r.country}`}>
                <td className="py-1.5">{r.country_label}</td>
                {years.map((y) => { const v = r.values.find((x) => x.year === y); return (
                  <td key={y} className={`mq-num text-right ${v?.type === "imf_projection" ? "text-violet-400" : ""}`} title={v?.revision != null ? `Revised from ${v.previous_value} (vintage ${v.vintage})` : v ? `vintage ${v.vintage}` : "not published"}>
                    {v ? formatNumber(v.value, locale, 1) : "—"}{v?.revision != null && <span className="block text-[9px] text-mq-warn">{v.revision > 0 ? "+" : ""}{formatNumber(v.revision, locale, 1)} rev.</span>}</td>); })}
              </tr>))}</tbody>
          </table>
        </div>
      )}
      <div className="flex flex-wrap items-center gap-2 text-[10px] text-mq-muted"><DataBadge status="forecast" testId="forecast-legend" /> <span>violet = IMF projection · plain = IMF historical value · unit: {data?.rows?.[0]?.unit}</span></div>
      <p className="text-[10px] text-mq-muted">{data?.classification} {data?.vintage_note} {data?.not_consensus}</p>
    </section>
  );
}
