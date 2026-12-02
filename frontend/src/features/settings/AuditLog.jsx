import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { useWorkspace } from "@/context/WorkspaceContext";
import { formatTimestamp } from "@/lib/format";

const ACTIONS = ["all", "owner_verified", "access_denied", "preferences_updated", "provider_updated"];

export function AuditLog() {
  const { api, timeZone, locale } = useWorkspace();
  const [action, setAction] = useState("all");
  const { data, isLoading } = useQuery({ queryKey: ["audit", action], queryFn: async () => (await api.get("/audit", { params: { action, limit: 30 } })).data });

  return (
    <section id="audit" className="mq-panel scroll-mt-4 p-4" data-testid="settings-section-audit">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2 className="text-sm font-semibold uppercase tracking-tight">Security & audit log</h2>
          <p className="mt-1 text-xs text-mq-muted">Sign-in verifications, denied access attempts and configuration changes. Sensitive values are redacted.</p>
        </div>
        <Select value={action} onValueChange={setAction}>
          <SelectTrigger className="h-8 w-48 bg-mq-input text-xs" data-testid="audit-action-filter"><SelectValue /></SelectTrigger>
          <SelectContent>{ACTIONS.map((a) => <SelectItem key={a} value={a}>{a.replace("_", " ")}</SelectItem>)}</SelectContent>
        </Select>
      </div>
      <div className="mt-3 overflow-x-auto">
        <table className="w-full min-w-[600px] text-left text-xs" data-testid="audit-log-table">
          <thead className="border-b border-mq-line"><tr className="mq-eyebrow"><th className="py-2 pr-3">Time</th><th className="py-2 pr-3">Action</th><th className="py-2">Details</th></tr></thead>
          <tbody>
            {isLoading && <tr><td colSpan={3} className="py-3 text-mq-muted">Loading…</td></tr>}
            {!isLoading && !data?.items?.length && <tr><td colSpan={3} className="py-3 text-mq-muted" data-testid="audit-log-empty">No entries.</td></tr>}
            {data?.items?.map((e) => (
              <tr key={e.id} className="border-b border-mq-line last:border-0">
                <td className="mq-num py-1.5 pr-3 text-mq-muted">{formatTimestamp(e.created_at, timeZone, locale, { second: "2-digit" })}</td>
                <td className="py-1.5 pr-3 font-mono">{e.action}</td>
                <td className="py-1.5 font-mono text-mq-muted">{Object.entries(e.details).map(([k, v]) => `${k}=${v}`).join(" · ") || "—"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}
