import { useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { Plus } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { useWorkspace } from "@/context/WorkspaceContext";
import { errorMessage } from "@/lib/api";
import { formatTimestamp } from "@/lib/format";
import { PageHead } from "@/features/markets/MarketsPage";
import { Pick, useProjects } from "@/features/notebook/AddToResearch";
import { ProjectDetail } from "@/features/notebook/ProjectDetail";

export const TYPES = [["company", "Company"], ["industry", "Industry"], ["sector", "Sector"], ["macroeconomic", "Macroeconomic"], ["supply_chain", "Supply chain"], ["thematic", "Thematic"], ["general", "General financial"]];
export const STATUSES = [["planned", "Planned"], ["in_progress", "In progress"], ["under_review", "Under review"], ["completed", "Completed"], ["archived", "Archived"]];

function NewProject({ onCreated }) {
  const { api } = useWorkspace();
  const [title, setTitle] = useState("");
  const [type, setType] = useState("company");
  const [busy, setBusy] = useState(false);
  const create = async () => {
    setBusy(true);
    try { const { data } = await api.post("/research/projects", { title, type }); setTitle(""); onCreated(data.id); } catch (err) { toast.error(errorMessage(err)); } finally { setBusy(false); }
  };
  return (
    <div className="flex flex-wrap gap-2" data-testid="new-project-form">
      <Input value={title} onChange={(e) => setTitle(e.target.value)} placeholder="New project title" className="h-8 w-64 bg-mq-input text-xs" data-testid="new-project-title" />
      <div className="w-40"><Pick value={type} onChange={setType} options={TYPES} testId="new-project-type" /></div>
      <Button size="sm" className="h-8 text-xs" disabled={!title.trim() || busy} onClick={create} data-testid="new-project-create"><Plus className="mr-1 h-3.5 w-3.5" />Create</Button>
    </div>
  );
}

export default function ResearchWorkspacePage() {
  const { timeZone, locale } = useWorkspace();
  const qc = useQueryClient();
  const [params, setParams] = useSearchParams();
  const [q, setQ] = useState("");
  const [type, setType] = useState("all");
  const [status, setStatus] = useState("open");
  const qs = new URLSearchParams({ ...(q ? { q } : {}), ...(type !== "all" ? { type } : {}), ...(status !== "open" ? { status } : {}) }).toString();
  const { data, isLoading } = useProjects(qs ? `?${qs}` : "");
  const id = params.get("id");
  const open = (pid) => { qc.invalidateQueries({ queryKey: ["research-projects"] }); setParams({ id: pid }); };
  if (id) return <ProjectDetail id={id} onBack={() => { setParams({}); qc.invalidateQueries({ queryKey: ["research-projects"] }); }} />;
  return (
    <div className="space-y-3" data-testid="research-workspace">
      <PageHead eyebrow="Research" title="Research Workspace" note="Private research projects. Facts, owner assumptions, interpretations and AI drafts are always labelled separately.">
        <NewProject onCreated={open} />
        <Link to="/filings" className="text-xs text-mq-accent" data-testid="open-filings">Corporate Filings</Link>
      </PageHead>
      <div className="flex flex-wrap gap-2">
        <Input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search title, question, tags" className="h-8 w-64 bg-mq-input text-xs" data-testid="project-search" />
        <div className="w-40"><Pick value={type} onChange={setType} options={[["all", "All types"], ...TYPES]} testId="project-filter-type" /></div>
        <div className="w-40"><Pick value={status} onChange={setStatus} options={[["open", "All open"], ...STATUSES]} testId="project-filter-status" /></div>
      </div>
      {isLoading ? <p className="text-xs text-mq-muted">Loading…</p> : !data?.items?.length ? <p className="mq-panel p-4 text-xs text-mq-muted" data-testid="projects-empty">No projects match. Create one above.</p> : (
        <div className="mq-panel overflow-x-auto"><table className="w-full text-xs" data-testid="projects-table">
          <thead className="text-left text-[10px] uppercase text-mq-muted"><tr><th className="p-2">Project</th><th>Type</th><th>Status</th><th>Instruments</th><th>Tags</th><th>Updated</th></tr></thead>
          <tbody>{data.items.map((p) => (
            <tr key={p.id} onClick={() => open(p.id)} className="cursor-pointer border-t border-mq-line/60 hover:bg-mq-hover" data-testid={`project-row-${p.id}`}>
              <td className="p-2 font-medium">{p.title}<span className="block text-[10px] text-mq-muted">{p.question}</span></td>
              <td>{TYPES.find(([k]) => k === p.type)?.[1]}</td><td>{STATUSES.find(([k]) => k === p.status)?.[1]}</td>
              <td className="font-mono text-[10px]">{p.instruments.join(", ") || "—"}</td><td>{p.tags.join(", ") || "—"}</td>
              <td className="mq-num text-[10px]">{formatTimestamp(p.updated_at, timeZone, locale)}</td>
            </tr>))}</tbody>
        </table></div>)}
    </div>
  );
}
