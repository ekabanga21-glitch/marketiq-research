import { useEffect, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { AlertDialog, AlertDialogAction, AlertDialogCancel, AlertDialogContent, AlertDialogDescription, AlertDialogFooter, AlertDialogHeader, AlertDialogTitle, AlertDialogTrigger } from "@/components/ui/alert-dialog";
import { useWorkspace } from "@/context/WorkspaceContext";
import { errorMessage } from "@/lib/api";
import { formatTimestamp, formatUsd } from "@/lib/format";

const FIELDS = [
  ["model", "Model identifier", "text"], ["input_per_million_usd", "Input $ / 1M tokens"], ["cached_input_per_million_usd", "Cached input $ / 1M"],
  ["output_per_million_usd", "Output $ / 1M tokens"], ["pricing_verified_on", "Prices verified on", "text"], ["daily_budget_usd", "Daily AI budget (USD)"],
  ["monthly_budget_usd", "Monthly AI budget (USD)"], ["event_max_output_tokens", "Max output tokens / event"], ["theme_max_output_tokens", "Max output tokens / theme batch"],
  ["timeout_seconds", "Request timeout (s)"], ["max_retries", "Max retries"],
];

export function AiEngineStatus() {
  const { api, timeZone, locale } = useWorkspace();
  const qc = useQueryClient();
  const { data } = useQuery({ queryKey: ["ai-status"], queryFn: async () => (await api.get("/ai/status")).data });
  const [form, setForm] = useState({});
  useEffect(() => { if (data) setForm(Object.fromEntries(FIELDS.map(([k]) => [k, data[k]]))); }, [data]);
  if (!data) return null;

  const call = async (fn, msg) => {
    try { const res = await fn(); qc.setQueryData(["ai-status"], res.data); qc.invalidateQueries({ queryKey: ["usage"] }); toast.success(msg); }
    catch (err) { toast.error(errorMessage(err)); }
  };
  const changed = Object.fromEntries(FIELDS.filter(([k, , t]) => String(form[k]) !== String(data[k])).map(([k, , t]) => [k, t === "text" ? form[k] : Number(form[k])]));
  return (
    <div className="space-y-3 md:col-span-2" data-testid="settings-ai-engine-status">
      <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-xs">
        <span>Paid requests: <span className={data.approved ? "text-mq-pos" : "text-mq-warn"} data-testid="ai-engine-state">
          {data.approved ? `Approved ${formatTimestamp(data.approved_at, timeZone, locale)}` : "Not approved — no AI request can be sent"}</span></span>
        <span>Key: <span className={data.key_configured ? "text-mq-pos" : "text-mq-warn"} data-testid="ai-key-status">{data.key_configured ? "Configured on server" : "Not configured"}</span></span>
        <span className="mq-num">Today {formatUsd(data.spend_today_usd, locale, 4)} · Month {formatUsd(data.spend_month_usd, locale, 4)}</span>
        <span className="mq-num">Cached analyses: {data.cached_analyses}</span>
        <span>Automatic processing: <span className="text-mq-muted">Off</span></span>
      </div>
      {!data.available && <p className="text-[11px] text-mq-warn" data-testid="ai-unavailable-reason">{data.unavailable_reason}</p>}
      <div className="grid gap-2 sm:grid-cols-3">
        {FIELDS.map(([k, label, t]) => (
          <label key={k} className="text-[11px] text-mq-muted">{label}
            <Input type={t || "number"} step="any" value={form[k] ?? ""} onChange={(e) => setForm((f) => ({ ...f, [k]: e.target.value }))}
              className="mq-num mt-0.5 h-8 bg-mq-input text-xs" data-testid={`ai-setting-${k}`} />
          </label>
        ))}
      </div>
      <p className="text-[11px] text-mq-muted">Prices from <a className="text-mq-accent underline" href={data.pricing_source} target="_blank" rel="noopener noreferrer">{data.pricing_source}</a>. Changing the model, prices, budgets or token limits withdraws approval. App-side limits are estimates, not provider billing caps — set a hard limit in your OpenAI project too.</p>
      <div className="flex flex-wrap gap-2">
        <Button size="sm" variant="secondary" className="h-8 text-xs" disabled={!Object.keys(changed).length} onClick={() => call(() => api.put("/ai/settings", changed), "AI settings saved")} data-testid="ai-settings-save">Save AI settings</Button>
        {!data.approved ? (
          <AlertDialog>
            <AlertDialogTrigger asChild><Button size="sm" className="h-8 text-xs" disabled={!data.key_configured || Object.keys(changed).length > 0} data-testid="ai-approve-button">Approve paid AI requests</Button></AlertDialogTrigger>
            <AlertDialogContent>
              <AlertDialogHeader><AlertDialogTitle>Approve paid OpenAI requests?</AlertDialogTitle>
                <AlertDialogDescription data-testid="ai-approve-summary">Model {data.model} at ${data.input_per_million_usd}/1M input and ${data.output_per_million_usd}/1M output tokens. Limits: ${data.daily_budget_usd}/day, ${data.monthly_budget_usd}/month. Requests are only sent when you press Analyze or Generate.</AlertDialogDescription>
              </AlertDialogHeader>
              <AlertDialogFooter><AlertDialogCancel>Cancel</AlertDialogCancel>
                <AlertDialogAction onClick={() => call(() => api.post("/ai/approve", { confirm: true }), "Paid AI requests approved")} data-testid="ai-approve-confirm">Approve</AlertDialogAction></AlertDialogFooter>
            </AlertDialogContent>
          </AlertDialog>
        ) : (
          <Button size="sm" variant="ghost" className="h-8 text-xs" onClick={() => call(() => api.post("/ai/revoke"), "Paid AI requests stopped")} data-testid="ai-revoke-button">Revoke approval</Button>
        )}
      </div>
    </div>
  );
}
