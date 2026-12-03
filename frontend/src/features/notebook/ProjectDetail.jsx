import { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { ArrowLeft, Trash2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { useWorkspace } from "@/context/WorkspaceContext";
import { errorMessage } from "@/lib/api";
import { formatTimestamp } from "@/lib/format";
import { Tabs } from "@/features/markets/MarketsPage";
import { CLASS_LABELS, Pick } from "@/features/notebook/AddToResearch";
import { STATUSES, TYPES } from "@/features/notebook/ResearchWorkspacePage";
import { OutputsPanel } from "@/features/notebook/OutputsPanel";
import { AssistantPanel } from "@/features/notebook/AssistantPanel";

const SECTIONS = [["thesis", "Research thesis"], ["supporting_evidence", "Supporting evidence"], ["contradictory_evidence", "Contradictory evidence"], ["assumption", "Key assumptions"],
  ["observation", "Analytical observations"], ["financial_driver", "Financial drivers"], ["catalyst", "Catalysts"], ["risk", "Risks"], ["open_question", "Open questions"], ["conclusion", "Research conclusions"]];
const NATURES = { fact: "Fact (sourced)", owner_assumption: "Owner assumption", interpretation: "Interpretation", ai_generated: "AI-generated", evidence_review: "Fact suspended - evidence review" };
const NATURE_CLS = { evidence_review: "text-mq-down", fact: "text-mq-up", owner_assumption: "text-mq-warn", interpretation: "text-mq-accent", ai_generated: "text-mq-down" };

export function useProject(id) {
  const { api } = useWorkspace();
  return useQuery({ queryKey: ["research-project", id], queryFn: async () => (await api.get(`/research/projects/${id}`)).data });
}

const list = (s) => s.split(",").map((x) => x.trim()).filter(Boolean);

function Overview({ p, save }) {
  const [f, setF] = useState({ ...p, instruments: p.instruments.join(", "), sectors: p.sectors.join(", "), industries: p.industries.join(", "), regions: p.regions.join(", "), tags: p.tags.join(", ") });
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });
  const fields = [["title", "Title"], ["question", "Research question"], ["instruments", "Linked instruments (ids, comma-separated)"], ["sectors", "Sectors"], ["industries", "Industries"], ["regions", "Countries / regions"], ["tags", "Tags"]];
  const areas = [["description", "Description"], ["objectives", "Objectives"], ["scope", "Scope"], ["notes", "Research notes"], ["conclusions", "Conclusions"]];
  return (
    <div className="grid gap-2 text-xs md:grid-cols-2" data-testid="project-overview">
      {fields.map(([k, l]) => <label key={k} className="space-y-1"><span className="text-[10px] uppercase text-mq-muted">{l}</span><Input value={f[k]} onChange={set(k)} className="h-8 bg-mq-input text-xs" data-testid={`project-field-${k}`} /></label>)}
      <label className="space-y-1"><span className="text-[10px] uppercase text-mq-muted">Type</span><Pick value={f.type} onChange={(v) => setF({ ...f, type: v })} options={TYPES} testId="project-field-type" /></label>
      <label className="space-y-1"><span className="text-[10px] uppercase text-mq-muted">Status</span><Pick value={f.status} onChange={(v) => setF({ ...f, status: v })} options={STATUSES} testId="project-field-status" /></label>
      {areas.map(([k, l]) => <label key={k} className="space-y-1 md:col-span-2"><span className="text-[10px] uppercase text-mq-muted">{l}</span><Textarea value={f[k]} onChange={set(k)} className="min-h-[60px] bg-mq-input text-xs" data-testid={`project-field-${k}`} /></label>)}
      <Button size="sm" className="h-8 w-40 text-xs" onClick={() => save({ ...f, instruments: list(f.instruments), sectors: list(f.sectors), industries: list(f.industries), regions: list(f.regions), tags: list(f.tags) })} data-testid="project-save">Save project</Button>
    </div>
  );
}

function Components({ id, items, evidence, call }) {
  const { api } = useWorkspace();
  const blank = { section: "thesis", nature: "owner_assumption", text: "", evidence_ids: [] };
  const [f, setF] = useState(blank);
  const [editing, setEditing] = useState(null);
  const [busy, setBusy] = useState(false);
  const submit = async () => {
    setBusy(true);
    const ok = await call(() => (editing ? api.put(`/research/projects/${id}/items/${editing}`, f) : api.post(`/research/projects/${id}/items`, f)));
    setBusy(false);
    if (ok) { setF(blank); setEditing(null); }
  };
  const edit = (i) => { setEditing(i.id); setF({ section: i.section, nature: i.nature, text: i.text, evidence_ids: i.evidence_ids }); };
  const natureOpts = Object.entries(NATURES).filter(([k]) => !["ai_generated", "evidence_review"].includes(k) || k === f.nature);
  return (
    <div className="space-y-3" data-testid="project-components">
      <div className="grid gap-2 text-xs md:grid-cols-3">
        <Pick value={f.section} onChange={(v) => setF({ ...f, section: v })} options={SECTIONS} testId="item-section" />
        <Pick value={f.nature} onChange={(v) => setF({ ...f, nature: v })} options={natureOpts} testId="item-nature" />
        <div className="flex flex-wrap gap-1">{evidence.map((e) => { const on = f.evidence_ids.includes(e.id); return <button type="button" key={e.id} onClick={() => setF({ ...f, evidence_ids: on ? f.evidence_ids.filter((x) => x !== e.id) : [...f.evidence_ids, e.id] })}
          className={`rounded border px-1.5 py-0.5 text-[10px] ${on ? "border-mq-accent text-mq-accent" : "border-mq-line text-mq-muted"}`} data-testid={`item-link-ev-${e.id}`}>{e.title.slice(0, 28)} · {CLASS_LABELS[e.classification]}</button>; })}</div>
        <Textarea value={f.text} onChange={(e) => setF({ ...f, text: e.target.value })} placeholder="Record text" className="min-h-[60px] bg-mq-input text-xs md:col-span-3" data-testid="item-text" />
        <p className="text-[10px] text-mq-muted md:col-span-2">A "fact" must link a primary or secondary source; a source is necessary but does not by itself prove a claim. Assumptions are never promoted automatically.</p>
        <div className="flex gap-2"><Button size="sm" className="h-8 text-xs" disabled={!f.text.trim() || busy} onClick={submit} data-testid="item-add">{busy ? "Saving…" : editing ? "Save changes" : "Add record"}</Button>
          {editing && <Button size="sm" variant="outline" className="h-8 text-xs" onClick={() => { setEditing(null); setF(blank); }} data-testid="item-cancel">Cancel</Button>}</div>
      </div>
      {SECTIONS.map(([k, l]) => { const rows = items.filter((i) => i.section === k); return rows.length ? (
        <section key={k} data-testid={`section-${k}`}><h4 className="mq-eyebrow">{l}</h4>
          <ul className="space-y-1">{rows.map((i) => <li key={i.id} className="flex items-start justify-between gap-2 border-b border-mq-line/50 py-1 text-xs" data-testid={`item-${i.id}`}>
            <span><span className={`mr-2 font-mono text-[10px] uppercase ${NATURE_CLS[i.nature]}`} data-testid={`item-nature-${i.id}`}>{NATURES[i.nature]}</span>{i.text}
              {i.evidence_ids.length > 0 && <span className="ml-1 text-[10px] text-mq-muted">({i.evidence_ids.length} source{i.evidence_ids.length > 1 ? "s" : ""})</span>}
              {i.review_reason && <span className="block text-[11px] text-mq-warn" data-testid={`item-review-${i.id}`}>{i.review_reason}</span>}</span>
            <span className="flex shrink-0 gap-2">{i.nature !== "ai_generated" && <button type="button" onClick={() => edit(i)} className="text-[11px] text-mq-muted hover:text-mq-accent" data-testid={`item-edit-${i.id}`}>Edit</button>}
              <button type="button" onClick={() => call(() => api.delete(`/research/projects/${id}/items/${i.id}`))} className="text-mq-muted hover:text-mq-down" data-testid={`item-delete-${i.id}`} aria-label="Remove"><Trash2 className="h-3.5 w-3.5" /></button></span></li>)}</ul></section>) : null; })}
    </div>
  );
}

function ExternalSource({ id, call }) {
  const { api } = useWorkspace();
  const [f, setF] = useState({ title: "", organization: "", url: "", published_at: "", excerpt: "", classification: "secondary", stance: "context" });
  const [busy, setBusy] = useState(false);
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });
  return (
    <div className="grid gap-2 border-t border-mq-line pt-2 text-xs md:grid-cols-4" data-testid="external-source-form">
      <p className="mq-eyebrow md:col-span-4">Owner-entered external source</p>
      {["title", "organization", "url", "published_at"].map((k) => <Input key={k} value={f[k]} onChange={set(k)} placeholder={k.replace("_", " ")} className="h-8 bg-mq-input text-xs" data-testid={`ext-${k}`} />)}
      <Textarea value={f.excerpt} onChange={set("excerpt")} placeholder="Relevant excerpt or observation" className="min-h-[50px] bg-mq-input text-xs md:col-span-2" data-testid="ext-excerpt" />
      <Pick value={f.classification} onChange={(v) => setF({ ...f, classification: v })} options={Object.entries(CLASS_LABELS).filter(([k]) => k !== "ai_interpretation")} testId="ext-class" />
      <Button size="sm" className="h-8 text-xs" disabled={!f.title || busy} onClick={async () => { setBusy(true); await call(() => api.post(`/research/projects/${id}/evidence`, { ref_type: "external", ...f })); setBusy(false); }} data-testid="ext-add">{busy ? "Adding…" : "Add source"}</Button>
    </div>
  );
}

function Evidence({ id, evidence, call }) {
  const { api, timeZone, locale } = useWorkspace();
  return (
    <div className="space-y-2" data-testid="project-evidence">
      {!evidence.length && <p className="text-xs text-mq-muted">No evidence yet. Use "Add to research" from News, Asset Explorer, Filings, Macro or Supply Chains, or add an external source below.</p>}
      {evidence.map((e) => (
        <div key={e.id} className="border-b border-mq-line/60 pb-2 text-xs" data-testid={`evidence-${e.id}`}>
          <div className="flex flex-wrap items-center justify-between gap-2">
            <span className="font-medium">{e.url ? <a href={e.url} target="_blank" rel="noopener noreferrer nofollow" className="hover:text-mq-accent">{e.title}</a> : e.title}</span>
            <span className="flex items-center gap-2">
              <Pick value={e.classification} onChange={(v) => call(() => api.put(`/research/projects/${id}/evidence/${e.id}`, { classification: v, stance: e.stance, owner_note: e.owner_note }))}
                options={Object.entries(CLASS_LABELS)} testId={`evidence-class-${e.id}`} />
              <Pick value={e.stance} onChange={(v) => call(() => api.put(`/research/projects/${id}/evidence/${e.id}`, { classification: e.classification, stance: v, owner_note: e.owner_note }))}
                options={[["supports", "Supports"], ["contradicts", "Contradicts"], ["context", "Context"]]} testId={`evidence-stance-${e.id}`} />
              <button type="button" onClick={() => call(() => api.delete(`/research/projects/${id}/evidence/${e.id}`))} className="text-mq-muted hover:text-mq-down" data-testid={`evidence-delete-${e.id}`} aria-label="Remove"><Trash2 className="h-3.5 w-3.5" /></button></span>
          </div>
          <p className="text-[10px] text-mq-muted">{e.ref_type.replace("_", " ")} · {e.organization || "—"} · published {e.published_at ? String(e.published_at).slice(0, 10) : "—"} · retrieved {formatTimestamp(e.retrieved_at, timeZone, locale)}
            {e.entity ? ` · ${e.entity}` : ""} · <span data-testid={`evidence-mode-${e.id}`}>{e.mode === "snapshot" ? "saved snapshot (not updated)" : "reference to current data"}</span>{e.ref_id ? ` · record ${e.ref_id}` : ""}</p>
          {e.excerpt && <p className="mt-1 whitespace-pre-wrap border-l-2 border-mq-line pl-2 text-mq-muted">{e.excerpt}</p>}
          {e.owner_note && <p className="mt-1 text-mq-warn">Owner note: {e.owner_note}</p>}
        </div>))}
      <ExternalSource id={id} call={call} />
    </div>
  );
}

export function ProjectDetail({ id, onBack }) {
  const { api, timeZone, locale } = useWorkspace();
  const qc = useQueryClient();
  const [tab, setTab] = useState("overview");
  const { data, isLoading, error } = useProject(id);
  const call = async (fn) => { try { await fn(); qc.invalidateQueries({ queryKey: ["research-project", id] }); return true; } catch (err) { toast.error(errorMessage(err)); return false; } };
  if (isLoading) return <p className="text-xs text-mq-muted">Loading…</p>;
  if (error) return <p className="text-xs text-mq-down" data-testid="project-error">{errorMessage(error)} <button type="button" onClick={onBack} className="underline">Back</button></p>;
  const p = data.project;
  return (
    <div className="space-y-3" data-testid="project-detail">
      <div className="mq-panel flex flex-wrap items-center justify-between gap-2 p-3">
        <div><button type="button" onClick={onBack} className="inline-flex items-center gap-1 text-[11px] text-mq-muted hover:text-mq-text" data-testid="project-back"><ArrowLeft className="h-3.5 w-3.5" />All projects</button>
          <h2 className="text-lg font-semibold" data-testid="project-title">{p.title}</h2>
          <p className="text-[10px] text-mq-muted">{TYPES.find(([k]) => k === p.type)?.[1]} · {STATUSES.find(([k]) => k === p.status)?.[1]} · {data.evidence.length} evidence · {data.items.length} records · updated {formatTimestamp(p.updated_at, timeZone, locale)}</p></div>
        <Button size="sm" variant="outline" className="h-8 text-xs" onClick={() => window.confirm("Delete this project? It is soft-deleted and hidden.") && call(() => api.delete(`/research/projects/${id}`)).then((ok) => ok && onBack())} data-testid="project-delete">Delete</Button>
      </div>
      <Tabs tabs={[["overview", "Overview"], ["components", "Research records"], ["evidence", "Evidence library"], ["outputs", "Research outputs"], ["assistant", "AI assistant"], ["activity", "Activity"]]} value={tab} onChange={setTab} testId="project-tab" />
      <section className="mq-panel p-3">
        {tab === "overview" && <Overview key={p.updated_at} p={p} save={(body) => call(() => api.put(`/research/projects/${id}`, body)).then((ok) => ok && toast.success("Saved"))} />}
        {tab === "components" && <Components id={id} items={data.items} evidence={data.evidence} call={call} />}
        {tab === "evidence" && <Evidence id={id} evidence={data.evidence} call={call} />}
        {tab === "outputs" && <OutputsPanel projectId={id} />}
        {tab === "assistant" && <AssistantPanel id={id} evidence={data.evidence} items={data.items} drafts={data.ai_drafts} call={call} />}
        {tab === "activity" && <ul className="space-y-1 text-xs" data-testid="project-activity">{data.activity.map((a) => <li key={a.id} className="border-b border-mq-line/50 py-1"><span className="mq-num text-[10px] text-mq-muted">{formatTimestamp(a.at, timeZone, locale)}</span> · {a.action.replaceAll("_", " ")} {a.detail && `— ${a.detail}`}</li>)}</ul>}
      </section>
    </div>
  );
}
