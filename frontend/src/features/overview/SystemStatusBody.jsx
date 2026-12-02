import { CheckCircle2, CircleDashed, Loader } from "lucide-react";
import { ROADMAP } from "@/app/navigation";
import { useWorkspace } from "@/context/WorkspaceContext";
import { formatTimestamp } from "@/lib/format";

function Stat({ label, value, testId }) {
  return (
    <div>
      <p className="mq-eyebrow">{label}</p>
      <p className="mq-num mt-0.5 text-sm text-mq-text" data-testid={testId}>{value}</p>
    </div>
  );
}

export function SystemStatusBody() {
  const { status, timeZone } = useWorkspace();
  return (
    <div className="grid flex-1 gap-4 md:grid-cols-[1fr_1.4fr]" data-testid="system-status-body">
      <div className="grid grid-cols-2 content-start gap-3">
        <Stat label="Phase" value={status ? `${status.phase} of 8` : "—"} testId="system-phase" />
        <Stat label="Environment" value={status?.environment || "—"} testId="system-environment" />
        <Stat label="Providers enabled" value={status ? status.providers_enabled : "—"} testId="system-providers-enabled" />
        <Stat label="Migrations" value={status ? status.migrations_applied.length : "—"} testId="system-migrations" />
        <Stat label="Registration" value={status?.registration || "—"} testId="system-registration" />
        <div className="col-span-2">
          <Stat label="Server time" value={status ? formatTimestamp(status.server_time, timeZone, undefined, { second: "2-digit" }) : "—"} testId="system-server-time" />
        </div>
      </div>
      <ol className="space-y-1" aria-label="Development roadmap">
        {ROADMAP.map((r) => {
          const state = !status ? "pending" : r.phase < status.phase ? "done" : r.phase === status.phase ? "active" : "pending";
          const Icon = state === "done" ? CheckCircle2 : state === "active" ? Loader : CircleDashed;
          return (
            <li key={r.phase} className="flex items-center gap-2 text-xs" data-testid={`roadmap-phase-${r.phase}`}>
              <Icon className={`h-3.5 w-3.5 shrink-0 ${state === "active" ? "text-mq-accent" : state === "done" ? "text-mq-pos" : "text-mq-muted"}`} aria-hidden="true" />
              <span className="mq-num w-5 text-mq-muted">P{r.phase}</span>
              <span className={state === "active" ? "text-mq-text" : "text-mq-muted"}>{r.title}</span>
              {state === "active" && <span className="ml-auto font-mono text-[9px] uppercase text-mq-accent">In progress</span>}
            </li>
          );
        })}
      </ol>
    </div>
  );
}
