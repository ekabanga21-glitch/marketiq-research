import { useMemo, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { ArrowDownUp, Download, ExternalLink, KeyRound, Lock } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Switch } from "@/components/ui/switch";
import { Skeleton } from "@/components/ui/skeleton";
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";
import { StatusPill } from "@/components/data/DataBadge";
import { PROVIDER_STATUSES } from "@/components/data/statuses";
import { useWorkspace } from "@/context/WorkspaceContext";
import { errorMessage } from "@/lib/api";
import { DataStatusLegend } from "@/features/data-sources/DataStatusLegend";

const SORTS = { name: (a, b) => a.name.localeCompare(b.name), phase: (a, b) => a.planned_phase - b.planned_phase, status: (a, b) => a.status.localeCompare(b.status) };

function LimitInput({ row, onSave }) {
  const [value, setValue] = useState(String(row.daily_request_limit));
  const commit = () => { const n = Number(value); if (Number.isInteger(n) && n !== row.daily_request_limit) onSave(row.id, { daily_request_limit: n }); };
  if (row.id === "openai") return <span className="text-[11px] text-mq-muted">Set in Settings</span>;
  return (
    <Input type="number" min={0} value={value} onChange={(e) => setValue(e.target.value)} onBlur={commit} onKeyDown={(e) => e.key === "Enter" && commit()}
      className="mq-num h-7 w-20 bg-mq-input text-right text-xs" aria-label={`${row.name} daily request limit`} data-testid={`provider-limit-${row.id}`} />
  );
}

function ProviderRow({ row, onSave }) {
  const st = PROVIDER_STATUSES[row.status];
  return (
    <tr id={row.id} className="border-b border-mq-line align-top transition-colors hover:bg-mq-hover" data-testid={`provider-row-${row.id}`}>
      <td className="px-3 py-2.5">
        <div className="flex items-center gap-1.5">
          <span className="text-sm font-medium">{row.name}</span>
          <a href={row.docs_url} target="_blank" rel="noopener noreferrer" className="text-mq-muted hover:text-mq-accent" aria-label={`${row.name} documentation`}><ExternalLink className="h-3 w-3" /></a>
        </div>
        <p className="mq-eyebrow mt-0.5">{row.category}</p>
        <p className="mt-1 max-w-sm text-xs leading-relaxed text-mq-muted">{row.coverage}</p>
        <p className="mt-1 text-[11px] text-mq-muted"><span className="text-mq-text">Regions:</span> {row.regions}</p>
      </td>
      <td className="px-3 py-2.5 text-xs text-mq-muted"><p>{row.freshness}</p><p className="mq-num mt-1 text-[11px] text-mq-text">{row.rate_limit}</p>
        <p className="mt-1 text-[11px]" data-testid={`provider-health-${row.id}`}>Last success: {row.last_success ? row.last_success.slice(0, 16).replace("T", " ") + " UTC" : "never"}{row.targets_with_errors ? ` · ${row.targets_with_errors} target(s) with errors` : ""}</p>
        {row.last_error && <p className="text-[11px] text-mq-neg">Last error: {row.last_error}</p>}</td>
      <td className="px-3 py-2.5 text-xs text-mq-muted"><p>{row.licensing}</p><p className="mt-1 text-[11px]">{row.deployment_notes}</p></td>
      <td className="mq-num px-3 py-2.5 text-xs">{row.cost}</td>
      <td className="px-3 py-2.5">
        {row.key_env === null && row.id !== "openai" ? <span className="text-[11px] text-mq-muted">None needed</span> : (
          <Tooltip>
            <TooltipTrigger asChild>
              <span tabIndex={0} className={`inline-flex items-center gap-1 text-[11px] ${row.key_configured ? "text-mq-pos" : "text-mq-warn"}`} data-testid={`provider-key-${row.id}`}>
                <KeyRound className="h-3 w-3" aria-hidden="true" />{row.key_configured ? "Configured" : "Not set"}
              </span>
            </TooltipTrigger>
            <TooltipContent className="max-w-xs text-xs">{row.key_label}. Keys are stored server-side only and requested in a secure card when this provider's phase begins.</TooltipContent>
          </Tooltip>
        )}
      </td>
      <td className="mq-num px-3 py-2.5 text-right text-xs">P{row.planned_phase}</td>
      <td className="px-3 py-2.5"><LimitInput row={row} onSave={onSave} /></td>
      <td className="px-3 py-2.5"><StatusPill tone={st.tone} label={st.label} testId={`provider-status-${row.id}`} /></td>
      <td className="px-3 py-2.5">
        {row.approved ? (
          <Switch checked={row.enabled} onCheckedChange={(v) => onSave(row.id, { enabled: v })} aria-label={`${row.enabled ? "Deactivate" : "Activate"} ${row.name}`} data-testid={`provider-toggle-${row.id}`} />
        ) : (
          <Tooltip>
            <TooltipTrigger asChild>
              <span tabIndex={0} className="inline-flex items-center gap-1 text-[11px] text-mq-muted" data-testid={`provider-locked-${row.id}`}><Lock className="h-3 w-3" />Locked</span>
            </TooltipTrigger>
            <TooltipContent className="max-w-xs text-xs">{row.approval_note}</TooltipContent>
          </Tooltip>
        )}
      </td>
    </tr>
  );
}

export default function DataSourcesPage() {
  const { api } = useWorkspace();
  const qc = useQueryClient();
  const [sort, setSort] = useState("phase");
  const { data, isLoading, isError, refetch } = useQuery({ queryKey: ["providers"], queryFn: async () => (await api.get("/providers")).data });
  const rows = useMemo(() => [...(data?.items || [])].sort(SORTS[sort]), [data, sort]);

  const save = async (id, patch) => {
    try {
      const { data: row } = await api.patch(`/providers/${id}`, patch);
      qc.setQueryData(["providers"], (old) => ({ ...old, items: old.items.map((r) => (r.id === id ? row : r)) }));
      qc.invalidateQueries({ queryKey: ["system-status"] });
      qc.invalidateQueries({ queryKey: ["notifications"] });
      toast.success("enabled" in patch ? `${row.name} ${patch.enabled ? "activated" : "deactivated"}` : `${row.name} daily limit updated`);
    } catch (err) { toast.error(errorMessage(err)); }
  };

  const exportCsv = async () => {
    try {
      const res = await api.get("/providers/export.csv", { responseType: "blob" });
      const url = URL.createObjectURL(res.data);
      const a = Object.assign(document.createElement("a"), { href: url, download: "marketiq_data_sources.csv" });
      a.click(); URL.revokeObjectURL(url);
    } catch (err) { toast.error(errorMessage(err)); }
  };

  const SortHead = ({ k, children, className = "" }) => (
    <th className={`px-3 py-2 ${className}`}>
      <button type="button" onClick={() => setSort(k)} className={`inline-flex items-center gap-1 hover:text-mq-text ${sort === k ? "text-mq-text" : ""}`} data-testid={`sort-providers-${k}`}>
        {children}<ArrowDownUp className="h-3 w-3" aria-hidden="true" />
      </button>
    </th>
  );

  return (
    <div className="space-y-4" data-testid="data-sources-view">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <p className="mq-eyebrow">System · Data Sources</p>
          <h1 className="mt-1 text-xl font-semibold tracking-tight sm:text-2xl">Data-source registry</h1>
          <p className="mt-1 max-w-3xl text-xs text-mq-muted">
            Coverage, freshness, limits, licensing and cost for each provider (verified {rows[0]?.last_verified || "—"}). Activation is manual and recorded; collection runs only on schedule or when you press Collect now, within each provider's daily limit.
          </p>
        </div>
        <Button variant="secondary" size="sm" className="h-8 text-xs" onClick={exportCsv} data-testid="data-sources-export-csv"><Download className="mr-1.5 h-3.5 w-3.5" />Export CSV</Button>
      </div>

      {isLoading && <Skeleton className="h-96" />}
      {isError && <div className="mq-panel p-4 text-sm" data-testid="data-sources-error">Could not load providers. <button className="text-mq-accent underline" onClick={() => refetch()}>Retry</button></div>}
      {!isLoading && !isError && (
        <div className="mq-panel overflow-x-auto">
          <table className="w-full min-w-[1100px] border-collapse text-left" data-testid="data-sources-table">
            <thead className="border-b border-mq-line">
              <tr className="mq-eyebrow">
                <SortHead k="name">Provider</SortHead>
                <th className="px-3 py-2">Freshness · Rate limit</th>
                <th className="px-3 py-2">Licensing</th>
                <th className="px-3 py-2">Cost</th>
                <th className="px-3 py-2">Key</th>
                <SortHead k="phase" className="text-right">Phase</SortHead>
                <th className="px-3 py-2">Daily limit</th>
                <SortHead k="status">Status</SortHead>
                <th className="px-3 py-2">Active</th>
              </tr>
            </thead>
            <tbody>{rows.map((r) => <ProviderRow key={r.id} row={r} onSave={save} />)}</tbody>
          </table>
        </div>
      )}
      <DataStatusLegend />
    </div>
  );
}
