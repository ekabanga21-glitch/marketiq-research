import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Skeleton } from "@/components/ui/skeleton";
import { DataBadge, StatusPill } from "@/components/data/DataBadge";
import { useWorkspace } from "@/context/WorkspaceContext";
import { formatNumber, formatTimestamp } from "@/lib/format";
import { CollectButton, PageHead, Tabs } from "@/features/markets/MarketsPage";

const iso = (d) => d.toISOString().slice(0, 10);
const add = (n) => { const d = new Date(); d.setDate(d.getDate() + n); return d; };
const monday = (offset) => { const d = new Date(); d.setDate(d.getDate() - ((d.getDay() + 6) % 7) + offset); return d; };
const RANGES = { today: () => [iso(add(0)), iso(add(0))], tomorrow: () => [iso(add(1)), iso(add(1))], this_week: () => [iso(monday(0)), iso(monday(6))],
  next_week: () => [iso(monday(7)), iso(monday(13))], past_2w: () => [iso(add(-14)), iso(add(0))], next_60: () => [iso(add(0)), iso(add(60))] };
const STATUS = { scheduled: "text-blue-500 border-blue-500/40 bg-blue-500/10", released: "text-emerald-500 border-emerald-500/40 bg-emerald-500/10",
  unconfirmed: "text-amber-500 border-amber-500/40 bg-amber-500/10" };

export function useCalendar(params) {
  const { api } = useWorkspace();
  return useQuery({ queryKey: ["calendar", params], queryFn: async () => (await api.get("/calendar", { params })).data });
}

export default function CalendarPage() {
  const { timeZone, locale } = useWorkspace();
  const [range, setRange] = useState("this_week");
  const [f, setF] = useState({});
  const [start, end] = RANGES[range]();
  const { data, isLoading } = useCalendar({ start, end, ...Object.fromEntries(Object.entries(f).filter(([, v]) => v)) });
  const sel = (k, opts, all) => (
    <Select value={f[k] || "__all"} onValueChange={(v) => setF((x) => ({ ...x, [k]: v === "__all" ? "" : v }))}>
      <SelectTrigger className="h-8 w-40 bg-mq-input text-xs" data-testid={`calendar-filter-${k}`}><SelectValue /></SelectTrigger>
      <SelectContent><SelectItem value="__all">{all}</SelectItem>{opts.map(([v, l]) => <SelectItem key={v} value={v}>{l}</SelectItem>)}</SelectContent>
    </Select>
  );
  return (
    <div className="space-y-3" data-testid="calendar-view">
      <PageHead eyebrow="Calendar · Economic releases" title="Economic Calendar" note={data?.coverage_note}><CollectButton jobs={["calendar", "macro"]} /></PageHead>
      <Tabs tabs={[["today", "Today"], ["tomorrow", "Tomorrow"], ["this_week", "This week"], ["next_week", "Next week"], ["past_2w", "Past 2 weeks"], ["next_60", "Next 60 days"]]} value={range} onChange={setRange} testId="calendar-range" />
      <div className="flex flex-wrap gap-2">
        {sel("country", [["United States", "United States"], ["Euro area", "Euro area"], ["United Kingdom", "United Kingdom"], ["Japan", "Japan"]], "All regions")}
        {sel("category", Object.entries(data?.categories || {}), "All categories")}
        {sel("importance", [["high", "High"], ["medium", "Medium"], ["low", "Low"]], "All importance")}
        {sel("status", [["scheduled", "Scheduled"], ["released", "Released"], ["unconfirmed", "Unconfirmed"]], "All statuses")}
      </div>
      <p className="text-[11px] text-mq-muted">Range {start} → {end} · calendar last collected {data?.last_success ? formatTimestamp(data.last_success, timeZone, locale) : "never"} · consensus estimates: <DataBadge status="unavailable" testId="calendar-consensus-unavailable" /> no authorized consensus provider on current plans.</p>
      {isLoading && <Skeleton className="h-64" />}
      {data && (
        <section className="mq-panel overflow-x-auto p-3">
          {!data.items.length ? <p className="text-xs text-mq-muted" data-testid="calendar-empty">No releases in this range for the tracked indicators.</p> : (
            <table className="w-full text-xs" data-testid="calendar-table">
              <thead className="text-left text-[10px] uppercase text-mq-muted"><tr className="border-b border-mq-line">
                <th className="py-1.5">Date</th><th>Release</th><th>Region</th><th>Importance</th><th>Status</th><th>Reference period · actual · previous · consensus · surprise</th></tr></thead>
              <tbody>{data.items.map((e) => (
                <tr key={e.id} className="border-b border-mq-line/60 align-top" data-testid={`calendar-row-${e.id}`}>
                  <td className="mq-num py-1.5">{e.date}<span className="block text-[9px] text-mq-muted">time n/a</span></td>
                  <td>{e.name}<span className="block text-[10px] text-mq-muted">{e.categories.join(", ")} · {e.source}</span></td>
                  <td>{e.countries.join(", ") || "—"}</td>
                  <td title={e.importance_basis}>{e.importance}</td>
                  <td><StatusPill tone={STATUS[e.status]} label={e.status} testId={`calendar-status-${e.id}`} /></td>
                  <td className="text-[11px]">{e.results.length ? e.results.map((r) => (
                    <p key={r.series_id}>{r.label}: {r.reference_period} · <b className="mq-num">{formatNumber(r.actual, locale, 2)}</b> {r.units} · prev {r.previous == null ? "—" : formatNumber(r.previous, locale, 2)}{r.previous_revised ? " (revised)" : ""} · consensus n/a · surprise n/a</p>))
                    : <span className="text-mq-muted">{e.status === "released" ? "Released — linked observation not yet collected" : e.status === "unconfirmed" ? "Date passed; publication not confirmed — not assumed released" : "Scheduled"}</span>}</td>
                </tr>))}</tbody>
            </table>
          )}
        </section>
      )}
    </div>
  );
}
