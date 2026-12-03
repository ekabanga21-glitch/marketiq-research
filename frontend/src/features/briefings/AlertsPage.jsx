import { useState } from "react";
import { Link } from "react-router-dom";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Switch } from "@/components/ui/switch";
import { useWorkspace } from "@/context/WorkspaceContext";
import { errorMessage } from "@/lib/api";
import { formatTimestamp } from "@/lib/format";
import { PageHead } from "@/features/markets/MarketsPage";
import { Pick } from "@/features/notebook/AddToResearch";

export const RULE_TYPES = [["watchlist_news", "Watchlist news"], ["price", "Asset price"], ["event", "Economic & filing events"], ["research", "Research monitoring"], ["system", "System"]];
const LABEL = Object.fromEntries(RULE_TYPES);
const DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"].map((d, i) => [String(i), d]);

function RuleForm({ onDone }) {
  const { api } = useWorkspace();
  const [f, setF] = useState({ name: "", type: "watchlist_news", instrument_id: "", mode: "pct_change_1d", threshold: "3", days_ahead: "2", min_quality: "material" });
  const set = (k) => (v) => setF((x) => ({ ...x, [k]: v?.target ? v.target.value : v }));
  const params = () => ({
    price: { instrument_id: f.instrument_id.trim(), mode: f.mode, threshold: Number(f.threshold) },
    event: { days_ahead: Number(f.days_ahead), importance: "high" }, watchlist_news: { min_quality: f.min_quality },
    research: { min_quality: f.min_quality }, system: { quota_pct: 80, repeat_errors: 3 },
  }[f.type]);
  const save = async () => {
    try { await api.post("/alert-rules", { name: f.name || LABEL[f.type], type: f.type, params: params() }); toast.success("Rule created"); onDone(); } catch (err) { toast.error(errorMessage(err)); }
  };
  return (
    <div className="mq-panel flex flex-wrap items-end gap-2 p-3" data-testid="rule-form">
      <Input value={f.name} onChange={set("name")} placeholder="Rule name" className="h-8 w-44 bg-mq-input text-xs" data-testid="rule-name" />
      <div className="w-48"><Pick value={f.type} onChange={set("type")} options={RULE_TYPES} testId="rule-type" /></div>
      {f.type === "price" && <>
        <Input value={f.instrument_id} onChange={set("instrument_id")} placeholder="Instrument id e.g. eq:aapl.us" className="h-8 w-48 bg-mq-input text-xs" data-testid="rule-instrument" />
        <div className="w-40"><Pick value={f.mode} onChange={set("mode")} options={[["pct_change_1d", "1-day move ≥ ±%"], ["above", "Close at/above"], ["below", "Close at/below"]]} testId="rule-mode" /></div>
        <Input value={f.threshold} onChange={set("threshold")} type="number" className="h-8 w-24 bg-mq-input text-xs" data-testid="rule-threshold" />
      </>}
      {f.type === "event" && <Input value={f.days_ahead} onChange={set("days_ahead")} type="number" min="0" max="14" className="h-8 w-24 bg-mq-input text-xs" data-testid="rule-days-ahead" />}
      {(f.type === "watchlist_news" || f.type === "research") && <div className="w-44"><Pick value={f.min_quality} onChange={set("min_quality")} options={[["material", "Material only"], ["emerging", "Material + emerging"]]} testId="rule-quality" /></div>}
      <Button size="sm" className="h-8 text-xs" onClick={save} data-testid="rule-save-btn">Add rule</Button>
    </div>
  );
}

function Rules() {
  const { api } = useWorkspace();
  const qc = useQueryClient();
  const { data } = useQuery({ queryKey: ["alert-rules"], queryFn: async () => (await api.get("/alert-rules")).data });
  const refresh = () => qc.invalidateQueries({ queryKey: ["alert-rules"] });
  const toggle = async (r) => { await api.put(`/alert-rules/${r.id}`, { name: r.name, type: r.type, params: r.params, enabled: !r.enabled }); refresh(); };
  const remove = async (r) => { await api.delete(`/alert-rules/${r.id}`); refresh(); };
  return (
    <section className="space-y-2" data-testid="alert-rules">
      <h2 className="mq-eyebrow">Alert rules</h2>
      <RuleForm onDone={refresh} />
      {data?.items?.map((r) => (
        <div key={r.id} className="mq-panel flex flex-wrap items-center gap-2 p-2 text-xs" data-testid={`rule-${r.id}`}>
          <Switch checked={r.enabled} onCheckedChange={() => toggle(r)} data-testid={`rule-toggle-${r.id}`} />
          <span className="font-semibold">{r.name}</span><span className="text-mq-muted">{LABEL[r.type]}</span>
          <span className="mq-num text-[10px] text-mq-muted">{JSON.stringify(r.params)}</span>
          {r.state?.note && <span className="text-[10px] text-mq-warn">{r.state.note}</span>}
          <Button size="sm" variant="ghost" className="ml-auto h-6 text-[11px]" onClick={() => remove(r)} data-testid={`rule-delete-${r.id}`}>Remove</Button>
        </div>
      ))}
    </section>
  );
}

function Automation() {
  const { api, timeZone, locale } = useWorkspace();
  const qc = useQueryClient();
  const { data } = useQuery({ queryKey: ["automation"], queryFn: async () => (await api.get("/automation/status")).data });
  const [draft, setDraft] = useState(null);
  const s = draft || data?.settings;
  if (!s) return null;
  const save = async () => { try { await api.put("/automation/settings", s); setDraft(null); qc.invalidateQueries({ queryKey: ["automation"] }); toast.success("Schedule saved"); } catch (err) { toast.error(errorMessage(err)); } };
  const upd = (k, v) => setDraft({ ...s, [k]: v });
  const run = data.last_run;
  return (
    <section className="mq-panel space-y-2 p-3 text-xs" data-testid="automation-panel">
      <h2 className="mq-eyebrow">Scheduling</h2>
      <div className="flex flex-wrap items-center gap-3">
        <label className="flex items-center gap-1">Daily <Switch checked={s.daily_enabled} onCheckedChange={(v) => upd("daily_enabled", v)} data-testid="auto-daily-toggle" /></label>
        <label className="flex items-center gap-1">Weekly <Switch checked={s.weekly_enabled} onCheckedChange={(v) => upd("weekly_enabled", v)} data-testid="auto-weekly-toggle" /></label>
        <label className="flex items-center gap-1">Alerts <Switch checked={s.alerts_enabled} onCheckedChange={(v) => upd("alerts_enabled", v)} data-testid="auto-alerts-toggle" /></label>
        <Input type="time" value={s.daily_time} onChange={(e) => upd("daily_time", e.target.value)} className="h-8 w-28 bg-mq-input text-xs" data-testid="auto-time" />
        <div className="w-24"><Pick value={String(s.weekly_day)} onChange={(v) => upd("weekly_day", Number(v))} options={DAYS} testId="auto-weekday" /></div>
        <Input value={s.timezone} onChange={(e) => upd("timezone", e.target.value)} className="h-8 w-44 bg-mq-input text-xs" data-testid="auto-timezone" />
        <Button size="sm" className="h-8 text-xs" disabled={!draft} onClick={save} data-testid="auto-save-btn">Save schedule</Button>
      </div>
      <p className="mq-num text-[11px] text-mq-muted" data-testid="automation-status">
        Job “{data.job.name}” every 15 min · last run {run ? `${formatTimestamp(run.started_at, timeZone, locale)} (${run.status})` : "never"} ·
        next daily {data.next.daily ? formatTimestamp(data.next.daily, timeZone, locale) : "disabled"} · next weekly {data.next.weekly ? formatTimestamp(data.next.weekly, timeZone, locale) : "disabled"}
        {data.last_error && <span className="text-mq-warn"> · last error: {data.last_error.error}</span>}
      </p>
    </section>
  );
}

export default function AlertsPage() {
  const { api, timeZone, locale } = useWorkspace();
  const qc = useQueryClient();
  const [type, setType] = useState("all");
  const [unread, setUnread] = useState(false);
  const params = { ...(type !== "all" && { type }), unread };
  const { data } = useQuery({ queryKey: ["alerts", params], queryFn: async () => (await api.get("/alerts", { params })).data, refetchInterval: 60000 });
  const refresh = () => { qc.invalidateQueries({ queryKey: ["alerts"] }); qc.invalidateQueries({ queryKey: ["briefings-overview"] }); };
  const mark = async (a) => { await api.post(`/alerts/${a.id}/read`, null, { params: { read: !a.read } }); refresh(); };
  const evaluate = async () => { try { const { data: r } = await api.post("/automation/evaluate"); toast.success(`${r.created} new alert(s) from ${r.rules} rule(s)`); refresh(); } catch (err) { toast.error(errorMessage(err)); } };
  return (
    <div className="space-y-4" data-testid="alerts-page">
      <PageHead eyebrow="System" title="Alerts" note="In-app notifications evaluated against stored data only. Duplicate triggers are suppressed; threshold rules notify on crossing and reset when the condition clears.">
        <Button size="sm" variant="outline" className="h-8 text-xs" onClick={evaluate} data-testid="evaluate-now-btn">Evaluate now</Button>
        <Button size="sm" variant="outline" className="h-8 text-xs" onClick={async () => { await api.post("/alerts/read-all"); refresh(); }} data-testid="alerts-read-all-btn">Mark all read</Button>
      </PageHead>
      <section className="space-y-2" data-testid="notification-center">
        <div className="flex items-center gap-3">
          <h2 className="mq-eyebrow">Notifications · <span data-testid="alerts-unread-count">{data?.unread ?? 0}</span> unread</h2>
          <div className="w-48"><Pick value={type} onChange={setType} options={[["all", "All types"], ...RULE_TYPES]} testId="alert-type-filter" /></div>
          <label className="flex items-center gap-1 text-xs">Unread only <Switch checked={unread} onCheckedChange={setUnread} data-testid="alert-unread-filter" /></label>
        </div>
        {!data?.items?.length && <p className="text-xs text-mq-muted" data-testid="alerts-empty">No notifications.</p>}
        {data?.items?.map((a) => (
          <div key={a.id} className={`mq-panel flex flex-wrap items-start gap-2 p-2 text-xs ${a.read ? "opacity-60" : ""}`} data-testid={`alert-${a.id}`}>
            <span className="rounded-[2px] bg-mq-hover px-1 text-[10px]">{LABEL[a.type]}</span>
            <div className="min-w-0 flex-1">
              <p className="text-mq-text">{a.title}</p>
              <p className="text-[11px] text-mq-muted">{a.detail}</p>
              <p className="mq-num text-[10px] text-mq-muted">Rule “{a.rule_name}” · entity {a.entity || "—"} · observed {a.observed || "—"} · created {formatTimestamp(a.created_at, timeZone, locale)}{" "}
                {a.source?.url ? <a href={a.source.url} target="_blank" rel="noreferrer" className="text-mq-accent hover:underline">source</a> : a.source?.link && <Link to={a.source.link} className="text-mq-accent hover:underline">open</Link>}</p>
            </div>
            <Button size="sm" variant="ghost" className="h-6 text-[11px]" onClick={() => mark(a)} data-testid={`alert-read-${a.id}`}>{a.read ? "Mark unread" : "Mark read"}</Button>
          </div>
        ))}
      </section>
      <Rules />
      <Automation />
    </div>
  );
}
