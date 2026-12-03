import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import { useWorkspace } from "@/context/WorkspaceContext";
import { Pick } from "@/features/notebook/AddToResearch";

const TASKS = [["summarize", "Summarize selected evidence"], ["compare_filings", "Compare filing excerpts"], ["period_changes", "Changes between reporting periods"],
  ["support_contradict", "Supporting vs contradictory evidence"], ["transmission", "Financial transmission channels"], ["supply_risks", "Documented supply chain risks"], ["draft_note", "Draft a research note"]];

function Cited({ title, rows }) {
  return rows?.length ? <div><p className="mq-eyebrow">{title}</p><ul className="list-disc pl-4">{rows.map((r) => <li key={r.statement}>{r.statement} <span className="font-mono text-[10px] text-mq-muted">[{r.source_ids.join(", ")}]</span></li>)}</ul></div> : null;
}

export function AssistantPanel({ id, evidence, items, drafts, call }) {
  const { api } = useWorkspace();
  const status = useQuery({ queryKey: ["assistant-status"], queryFn: async () => (await api.get("/research/assistant/status")).data, retry: false });
  const [task, setTask] = useState("summarize");
  const [question, setQuestion] = useState("");
  const [sel, setSel] = useState([]);
  const max = status.data?.limits?.max_sources || 12;
  const available = status.data?.available;
  const toggle = (eid) => setSel(sel.includes(eid) ? sel.filter((x) => x !== eid) : sel.length < max ? [...sel, eid] : sel);
  return (
    <div className="space-y-3 text-xs" data-testid="assistant-panel">
      <p className="rounded border border-mq-warn/50 p-2 text-mq-warn" data-testid="assistant-label">
        {status.data?.label || "AI assistant"} {status.isError ? "Unavailable for this account." : !available ? `Currently unavailable: ${status.data?.reason || "checking…"}.` : ""} Outputs are drafts until you accept them, and stay labelled AI-generated.</p>
      <div className="grid gap-2 md:grid-cols-3">
        <Pick value={task} onChange={setTask} options={TASKS} testId="assistant-task" />
        <Textarea value={question} onChange={(e) => setQuestion(e.target.value)} placeholder="Your research question" className="min-h-[40px] bg-mq-input text-xs md:col-span-2" data-testid="assistant-question" />
      </div>
      <p className="mq-eyebrow">Sources sent to the assistant ({sel.length}/{max}) — nothing else from your database is shared</p>
      <div className="flex flex-wrap gap-1">{evidence.map((e) => <button type="button" key={e.id} onClick={() => toggle(e.id)} className={`rounded border px-1.5 py-0.5 text-[10px] ${sel.includes(e.id) ? "border-mq-accent text-mq-accent" : "border-mq-line text-mq-muted"}`} data-testid={`assistant-src-${e.id}`}>{e.title.slice(0, 40)}</button>)}</div>
      <Button size="sm" className="h-8 text-xs" disabled={!available || !sel.length || question.length < 5}
        onClick={() => call(() => api.post(`/research/projects/${id}/assistant`, { task, question, evidence_ids: sel, item_ids: items.filter((i) => i.nature !== "ai_generated").slice(0, 10).map((i) => i.id) }))} data-testid="assistant-run">Run assistant</Button>
      {drafts.map((d) => (
        <div key={d.id} className="space-y-1 border-t border-mq-line pt-2" data-testid={`draft-${d.id}`}>
          <p className="mq-eyebrow">AI-generated draft · {d.task} · {d.status}</p>
          {d.output.insufficient_evidence && <p className="text-mq-warn">The assistant reported insufficient evidence.</p>}
          <Cited title="Factual findings" rows={d.output.factual_findings} /><Cited title="Interpretation" rows={d.output.interpretation} /><Cited title="Contradictory evidence" rows={d.output.contradictory_evidence} />
          {["assumptions", "uncertainties", "missing_information", "suggested_questions"].map((k) => d.output[k]?.length ? <p key={k}><span className="mq-eyebrow">{k.replace("_", " ")}:</span> {d.output[k].join(" · ")}</p> : null)}
          {d.validation?.citation_warnings?.map((w) => <p key={w} className="text-mq-down">{w}</p>)}
          {d.status === "draft" && <Button size="sm" variant="outline" className="h-7 text-xs" onClick={() => call(() => api.post(`/research/projects/${id}/assistant/${d.id}/accept`, { parts: ["factual_findings", "interpretation", "contradictory_evidence"] }))} data-testid={`draft-accept-${d.id}`}>Accept into research records (labelled AI-generated)</Button>}
        </div>))}
    </div>
  );
}
