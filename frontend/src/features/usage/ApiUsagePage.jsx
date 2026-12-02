import { useQuery } from "@tanstack/react-query";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip as ReTooltip, XAxis, YAxis } from "recharts";
import { Skeleton } from "@/components/ui/skeleton";
import { useWorkspace } from "@/context/WorkspaceContext";
import { formatNumber, formatTimestamp, formatUsd } from "@/lib/format";

const BUDGET_TONE = { ok: "bg-mq-pos", warning: "bg-mq-warn", suspended: "bg-mq-neg" };
const BUDGET_LABEL = { ok: "Within budget", warning: "Warning threshold reached", suspended: "Suspended — budget reached" };

function Meter({ label, value, max, display, tone, testId }) {
  const pct = max > 0 ? Math.min(100, (value / max) * 100) : 100;
  return (
    <div className="mq-panel p-4" data-testid={testId}>
      <p className="mq-eyebrow">{label}</p>
      <p className="mq-num mt-1 text-xl font-semibold">{display}</p>
      <div className="mt-3 h-1.5 w-full overflow-hidden rounded-full bg-mq-chip" role="progressbar" aria-valuenow={Math.round(pct)} aria-valuemin={0} aria-valuemax={100} aria-label={label}>
        <div className={`h-full ${tone} transition-[width] duration-500`} style={{ width: `${pct}%` }} />
      </div>
      <p className="mq-num mt-1 text-[11px] text-mq-muted">{pct.toFixed(1)}% used</p>
    </div>
  );
}

export default function ApiUsagePage() {
  const { api, timeZone, locale } = useWorkspace();
  const { data, isLoading, isError, refetch } = useQuery({ queryKey: ["usage"], queryFn: async () => (await api.get("/usage/summary")).data, refetchInterval: 120000 });

  if (isLoading) return <Skeleton className="h-96" />;
  if (isError) return <div className="mq-panel p-4 text-sm" data-testid="api-usage-error">Could not load usage. <button className="text-mq-accent underline" onClick={() => refetch()}>Retry</button></div>;

  return (
    <div className="space-y-4" data-testid="api-usage-view">
      <div>
        <p className="mq-eyebrow">System · API Usage</p>
        <h1 className="mt-1 text-xl font-semibold tracking-tight sm:text-2xl">API usage & budget</h1>
        <p className="mt-1 max-w-3xl text-xs text-mq-muted" data-testid="api-usage-note">{data.note} Period: UTC calendar month starting {formatTimestamp(data.period_start, "UTC", locale, { hour: undefined, minute: undefined, timeZoneName: undefined })}.</p>
      </div>

      <div className="grid gap-3 md:grid-cols-3">
        <Meter label="Monthly spend estimate" value={data.month_spend_estimate_usd} max={data.monthly_budget_usd} tone={BUDGET_TONE[data.status]}
          display={`${formatUsd(data.month_spend_estimate_usd, locale)} / ${formatUsd(data.monthly_budget_usd, locale)}`} testId="api-monthly-budget-bar" />
        <Meter label="AI analyses today (UTC)" value={data.ai_calls_today} max={data.daily_ai_limit} tone="bg-mq-accent"
          display={`${formatNumber(data.ai_calls_today, locale)} / ${formatNumber(data.daily_ai_limit, locale)}`} testId="api-daily-ai-meter" />
        <div className="mq-panel p-4" data-testid="api-budget-status">
          <p className="mq-eyebrow">Budget guard</p>
          <p className={`mt-1 text-sm font-medium ${data.status === "ok" ? "text-mq-pos" : data.status === "warning" ? "text-mq-warn" : "text-mq-neg"}`}>{BUDGET_LABEL[data.status]}</p>
          <p className="mq-num mt-2 text-xs text-mq-muted">Projected month: {formatUsd(data.projected_month_spend_usd, locale)}</p>
          <p className="mq-num text-xs text-mq-muted">Warning at {data.budget_warning_pct}% · auto-suspend at 100%</p>
        </div>
      </div>

      {data.ai && (
        <section className="mq-panel p-4" data-testid="api-usage-ai">
          <h2 className="text-sm font-semibold uppercase tracking-tight">AI usage (OpenAI · {data.ai.model})</h2>
          <div className="mq-num mt-2 grid gap-2 text-xs sm:grid-cols-4">
            <span>Requests: {formatNumber(data.ai.requests, locale)} ({data.ai.failed} failed, {data.ai.retries} retries)</span>
            <span>Tokens: {formatNumber(data.ai.input_tokens, locale)} in / {formatNumber(data.ai.output_tokens, locale)} out</span>
            <span data-testid="api-usage-ai-today">Today: {formatUsd(data.ai.today_cost_usd, locale, 4)} / {formatUsd(data.ai.daily_budget_usd, locale)}</span>
            <span data-testid="api-usage-ai-month">Month: {formatUsd(data.ai.month_cost_usd, locale, 4)} / {formatUsd(data.ai.monthly_budget_usd, locale)}</span>
          </div>
          <p className="mt-2 text-[11px] text-mq-muted">Prices: ${data.ai.input_per_million_usd}/1M input, ${data.ai.output_per_million_usd}/1M output · {data.ai.approved ? "Paid requests approved" : "Paid requests not approved"}. {data.ai.note}</p>
        </section>
      )}

      <section className="mq-panel p-4">
        <h2 className="text-sm font-semibold uppercase tracking-tight">Daily requests this month</h2>
        <div className="mt-3 h-44" data-testid="api-usage-daily-chart">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={data.daily_series} margin={{ left: -20, right: 4 }}>
              <CartesianGrid stroke="var(--mq-border)" vertical={false} />
              <XAxis dataKey="date" tick={{ fill: "var(--mq-muted)", fontSize: 10, fontFamily: "IBM Plex Mono" }} tickFormatter={(d) => d.slice(8)} />
              <YAxis allowDecimals={false} tick={{ fill: "var(--mq-muted)", fontSize: 10, fontFamily: "IBM Plex Mono" }} />
              <ReTooltip contentStyle={{ background: "var(--mq-card)", border: "1px solid var(--mq-border)", fontSize: 12 }} />
              <Bar dataKey="requests" fill="var(--mq-accent)" />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </section>

      <section className="mq-panel overflow-x-auto">
        <table className="w-full min-w-[760px] text-left" data-testid="api-usage-breakdown-table">
          <thead className="border-b border-mq-line"><tr className="mq-eyebrow">
            <th className="px-3 py-2">Provider</th><th className="px-3 py-2">Active</th><th className="px-3 py-2 text-right">Today</th>
            <th className="px-3 py-2 text-right">Daily limit</th><th className="px-3 py-2 text-right">Month</th><th className="px-3 py-2 text-right">Errors</th>
            <th className="px-3 py-2 text-right">Est. cost</th><th className="px-3 py-2">Last used</th>
          </tr></thead>
          <tbody>
            {data.providers.map((p) => (
              <tr key={p.provider_id} className="border-b border-mq-line text-xs hover:bg-mq-hover" data-testid={`usage-row-${p.provider_id}`}>
                <td className="px-3 py-2">{p.name}</td>
                <td className="px-3 py-2 text-mq-muted">{p.enabled ? "Yes" : "No"}</td>
                <td className="mq-num px-3 py-2 text-right">{formatNumber(p.requests_today, locale)}</td>
                <td className="mq-num px-3 py-2 text-right">{formatNumber(p.daily_limit, locale)}</td>
                <td className="mq-num px-3 py-2 text-right">{formatNumber(p.month_requests, locale)}</td>
                <td className="mq-num px-3 py-2 text-right">{formatNumber(p.errors, locale)}</td>
                <td className="mq-num px-3 py-2 text-right">{formatUsd(p.month_cost_estimate_usd, locale, 4)}</td>
                <td className="mq-num px-3 py-2 text-mq-muted">{formatTimestamp(p.last_used_at, timeZone, locale)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>

      <section className="mq-panel p-4">
        <h2 className="text-sm font-semibold uppercase tracking-tight">Usage history</h2>
        {data.history.length === 0 ? (
          <p className="mt-2 text-xs text-mq-muted" data-testid="api-usage-history-empty">No external requests have been made. Collection begins in Phase 2.</p>
        ) : (
          <ul className="mt-2 divide-y divide-mq-line" data-testid="api-usage-history">
            {data.history.map((h) => (
              <li key={h.id} className="mq-num flex gap-3 py-1.5 text-xs">
                <span className="text-mq-muted">{formatTimestamp(h.occurred_at, timeZone, locale)}</span><span>{h.provider_id}</span>
                <span className="text-mq-muted">{h.operation}</span>{h.input_tokens != null && <span className="text-mq-muted">{h.input_tokens}+{h.output_tokens} tok · {formatUsd(h.estimated_cost_usd, locale, 4)}</span>}<span className="ml-auto">{h.success ? "OK" : `ERR ${h.status_code ?? ""}`}</span>
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  );
}
