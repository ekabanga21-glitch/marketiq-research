import { useQuery } from "@tanstack/react-query";
import { useWorkspace } from "@/context/WorkspaceContext";

export function AiEngineStatus() {
  const { api } = useWorkspace();
  const { data } = useQuery({ queryKey: ["ai-status"], queryFn: async () => (await api.get("/ai/status")).data });
  if (!data) return null;
  return (
    <div className="rounded-[3px] border border-mq-line p-3 md:col-span-2" data-testid="settings-ai-engine-status">
      <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-xs">
        <span>Engine: <span className={data.enabled ? "text-mq-pos" : "text-mq-warn"} data-testid="ai-engine-state">{data.enabled ? "Active" : `Inactive — activation in Phase ${data.activation_phase}`}</span></span>
        <span className="mq-num">Standard model: {data.tiers.standard || "not selected"}</span>
        <span className="mq-num">Advanced model: {data.tiers.advanced || "not selected"}</span>
        <span className="mq-num">Cached analyses: {data.cached_analyses}</span>
      </div>
      <ul className="mt-2 grid gap-x-4 gap-y-0.5 text-[11px] text-mq-muted md:grid-cols-2">
        {data.capabilities.map((c) => <li key={c}>· {c}</li>)}
      </ul>
      <p className="mt-2 text-[11px] text-mq-muted">No AI requests are possible until Phase 3, when models, prices and keys are configured.</p>
    </div>
  );
}
