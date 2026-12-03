import { useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { useWorkspace } from "@/context/WorkspaceContext";
import { errorMessage } from "@/lib/api";
import { formatTimestamp } from "@/lib/format";
import { PageHead } from "@/features/markets/MarketsPage";
import { AddToResearch, CLASS_LABELS, Pick } from "@/features/notebook/AddToResearch";
import { InstrumentPicker } from "@/features/filings/FilingsPage";
import { RelationshipGraph } from "@/features/supply/RelationshipGraph";

const KINDS = [["listed_company", "Listed company"], ["private_company", "Private company"], ["industry", "Industry"], ["commodity", "Commodity"], ["region", "Geographic region"], ["infrastructure", "Infrastructure"], ["product", "Product / technology"]];
const REL = [["supplier_to_customer", "Supplier → customer"], ["customer_of_supplier", "Customer ← supplier"], ["manufacturer_to_product", "Manufacturer → product"], ["company_to_manufacturing_region", "Company → manufacturing region"],
  ["company_to_commodity_input", "Company → commodity input"], ["company_to_infrastructure", "Company → infrastructure dependency"], ["company_to_industry_exposure", "Company → industry exposure"],
  ["distributor_to_manufacturer", "Distributor → manufacturer"], ["commercial_partnership", "Documented commercial partnership"], ["other_dependency", "Other defined dependency"]];
const STATUS = [["evidence_review", "Evidence review (suspended)"], ["documented", "Documented"], ["hypothesis", "Owner hypothesis"], ["unverified", "Unverified report"], ["historical", "Historical / possibly outdated"], ["contradicted", "Contradicted"]];
const RISKS = ["supplier_concentration", "customer_concentration", "geographic_concentration", "commodity_dependency", "manufacturing_bottleneck", "infrastructure_constraint", "logistics_disruption", "regulatory_exposure", "demand_sensitivity"];
const label = (arr, k) => arr.find(([v]) => v === k)?.[1] || k;

function NewEntity({ onCreated }) {
  const { api } = useWorkspace();
  const [kind, setKind] = useState("private_company");
  const [name, setName] = useState("");
  const [distinct, setDistinct] = useState(false);
  const [busy, setBusy] = useState(false);
  const create = async (body) => { setBusy(true); try { const { data } = await api.post("/supply/entities", { ...body, confirm_distinct: distinct }); onCreated(data.id); setName(""); } catch (err) { toast.error(errorMessage(err)); } finally { setBusy(false); } };
  return (
    <div className="flex flex-wrap items-center gap-2 text-xs" data-testid="new-entity-form">
      <div className="w-44"><Pick value={kind} onChange={setKind} options={KINDS} testId="entity-kind" /></div>
      {kind === "listed_company" ? <InstrumentPicker onPick={(i) => create({ kind, name: i.name, instrument_id: i.id })} testId="entity-instrument" /> : (<>
        <Input value={name} onChange={(e) => setName(e.target.value)} placeholder="Entity name" className="h-8 w-56 bg-mq-input text-xs" data-testid="entity-name" />
        <Button size="sm" className="h-8 text-xs" disabled={!name.trim() || busy} onClick={() => create({ kind, name })} data-testid="entity-create">Add entity</Button></>)}
      <label className="flex items-center gap-1 text-[10px] text-mq-muted"><input type="checkbox" checked={distinct} onChange={(e) => setDistinct(e.target.checked)} data-testid="entity-distinct" />Confirm distinct from similarly named entities</label>
    </div>
  );
}

function SourceFields({ src, setSrc }) {
  return (
    <div className="grid gap-2 md:grid-cols-3">
      <Pick value={src.ref_type} onChange={(v) => setSrc({ ...src, ref_type: v })} options={[["none", "No source yet"], ["filing", "SEC filing (accession)"], ["news_article", "Stored news article (id)"], ["external", "External source"]]} testId="rel-src-type" />
      {src.ref_type === "external" ? (<>
        <Input value={src.title} onChange={(e) => setSrc({ ...src, title: e.target.value })} placeholder="Source title" className="h-8 bg-mq-input text-xs" data-testid="rel-src-title" />
        <Input value={src.url} onChange={(e) => setSrc({ ...src, url: e.target.value })} placeholder="https://…" className="h-8 bg-mq-input text-xs" data-testid="rel-src-url" />
        <Pick value={src.classification} onChange={(v) => setSrc({ ...src, classification: v })} options={Object.entries(CLASS_LABELS).filter(([k]) => k !== "ai_interpretation")} testId="rel-src-class" />
        <Input value={src.excerpt} onChange={(e) => setSrc({ ...src, excerpt: e.target.value })} placeholder="Supporting excerpt" className="h-8 bg-mq-input text-xs md:col-span-2" data-testid="rel-src-excerpt" /></>)
        : src.ref_type !== "none" && <Input value={src.ref_id} onChange={(e) => setSrc({ ...src, ref_id: e.target.value })} placeholder={src.ref_type === "filing" ? "0000320193-26-000020" : "article id"} className="h-8 bg-mq-input text-xs" data-testid="rel-src-id" />}
    </div>
  );
}

function NewRelationship({ focal, entities, done, initial = null, onCancel }) {
  const { api } = useWorkspace();
  const [f, setF] = useState(initial ? { other: initial.source_id === focal ? initial.target_id : initial.source_id, outgoing: initial.source_id === focal, type: initial.type,
    status: initial.status === "evidence_review" ? "documented" : initial.status, description: initial.description, effective_date: initial.effective_date || "" }
    : { other: "", outgoing: true, type: "supplier_to_customer", status: "unverified", description: "", effective_date: "" });
  const [remove, setRemove] = useState([]);
  const [busy, setBusy] = useState(false);
  const [src, setSrc] = useState({ ref_type: "none", ref_id: "", title: "", url: "", excerpt: "", classification: "secondary" });
  const [q, setQ] = useState({ use: false, metric: "revenue_exposure", value: "", unit: "%", denominator: "", period: "", basis: "owner_assumption" });
  const save = async () => {
    const sources = src.ref_type === "none" ? [] : [src.ref_type === "external" ? { ref_type: "external", title: src.title, url: src.url, excerpt: src.excerpt, classification: src.classification } : { ref_type: src.ref_type, ref_id: src.ref_id }];
    const quantitative = q.use ? [{ metric: q.metric, value: Number(q.value), unit: q.unit, denominator: q.denominator, period: q.period, basis: q.basis, ...(q.basis === "evidence" ? { source_index: initial ? initial.sources.length - remove.length : 0 } : {}) }] : [];
    const body = { source_id: f.outgoing ? focal : f.other, target_id: f.outgoing ? f.other : focal, type: f.type, status: f.status, description: f.description, effective_date: f.effective_date || null, sources,
      quantitative: initial ? [...initial.quantitative.filter((x) => !x.needs_review).map(({ label: _l, needs_review: _n, ...x }) => x), ...quantitative] : quantitative, ...(initial ? { remove_sources: remove } : {}) };
    setBusy(true);
    try {
      const { data } = initial ? await api.put(`/supply/relationships/${initial.id}`, body) : await api.post("/supply/relationships", body);
      toast.success(data.status === "evidence_review" ? "Saved — documented status suspended pending evidence review" : "Relationship saved"); done();
    } catch (err) { toast.error(errorMessage(err)); } finally { setBusy(false); }
  };
  return (
    <div className="space-y-2 border-t border-mq-line pt-2 text-xs" data-testid="new-relationship-form">
      <p className="mq-eyebrow">{initial ? "Edit relationship (existing sources are kept unless removed)" : "Record a relationship from identified evidence"}</p>
      {initial?.sources?.map((s, i) => <label key={i} className="flex items-center gap-1 text-[11px]"><input type="checkbox" checked={remove.includes(i)} onChange={(e) => setRemove(e.target.checked ? [...remove, i] : remove.filter((x) => x !== i))} data-testid={`rel-remove-src-${i}`} />Remove source: {s.title} ({CLASS_LABELS[s.classification]})</label>)}
      <div className="grid gap-2 md:grid-cols-4">
        <Pick value={f.outgoing ? "out" : "in"} onChange={(v) => setF({ ...f, outgoing: v === "out" })} options={[["out", "This entity is the source"], ["in", "This entity is the target"]]} testId="rel-direction" />
        <Pick value={f.other} onChange={(v) => setF({ ...f, other: v })} options={entities.filter((e) => e.id !== focal).map((e) => [e.id, `${e.name} (${label(KINDS, e.kind)})`])} testId="rel-other" placeholder="Other entity" />
        <Pick value={f.type} onChange={(v) => setF({ ...f, type: v })} options={REL} testId="rel-type" />
        <Pick value={f.status} onChange={(v) => setF({ ...f, status: v })} options={STATUS.slice(1)} testId="rel-status" />
        <Textarea value={f.description} onChange={(e) => setF({ ...f, description: e.target.value })} placeholder="Description of the relationship" className="min-h-[40px] bg-mq-input text-xs md:col-span-3" data-testid="rel-description" />
        <Input value={f.effective_date} onChange={(e) => setF({ ...f, effective_date: e.target.value })} placeholder="Effective / publication date" className="h-8 bg-mq-input text-xs" data-testid="rel-date" />
      </div>
      <SourceFields src={src} setSrc={setSrc} />
      <label className="flex items-center gap-1 text-[11px]"><input type="checkbox" checked={q.use} onChange={(e) => setQ({ ...q, use: e.target.checked })} data-testid="rel-quant-toggle" />Add a quantitative exposure (only with a cited source or as a labelled assumption)</label>
      {q.use && <div className="grid gap-2 md:grid-cols-6">
        <Pick value={q.metric} onChange={(v) => setQ({ ...q, metric: v })} options={[["revenue_exposure", "Revenue exposure"], ["customer_concentration", "Customer concentration"], ["procurement_exposure", "Procurement exposure"], ["geographic_revenue_exposure", "Geographic revenue"], ["production_concentration", "Production concentration"]]} testId="rel-quant-metric" />
        {["value", "unit", "denominator", "period"].map((k) => <Input key={k} value={q[k]} onChange={(e) => setQ({ ...q, [k]: e.target.value })} placeholder={k} className="h-8 bg-mq-input text-xs" data-testid={`rel-quant-${k}`} />)}
        <Pick value={q.basis} onChange={(v) => setQ({ ...q, basis: v })} options={[["owner_assumption", "Owner assumption"], ["evidence", "From the cited source"]]} testId="rel-quant-basis" /></div>}
      <div className="flex gap-2"><Button size="sm" className="h-8 text-xs" disabled={!f.other || !f.description || busy} onClick={save} data-testid="rel-save">{busy ? "Saving…" : "Save relationship"}</Button>
        {initial && <Button size="sm" variant="outline" className="h-8 text-xs" onClick={onCancel} data-testid="rel-edit-cancel">Cancel</Button>}</div>
    </div>
  );
}

function RelTable({ title, rows, focal, onSelect, testId }) {
  return (
    <div data-testid={testId}><p className="mq-eyebrow">{title} ({rows.length})</p>
      {!rows.length ? <p className="text-[11px] text-mq-muted">None recorded.</p> : <table className="w-full text-xs"><tbody>{rows.map((r) => (
        <tr key={r.id} onClick={() => onSelect(r.id)} className="cursor-pointer border-t border-mq-line/60 hover:bg-mq-hover" data-testid={`rel-row-${r.id}`}>
          <td className="py-1">{r.source_id === focal ? r.target_name : r.source_name}</td><td>{label(REL, r.type)}</td>
          <td><span className={r.status === "documented" ? "text-mq-up" : r.status === "contradicted" ? "text-mq-down" : "text-mq-warn"} data-testid={`rel-status-${r.id}`}>{label(STATUS, r.status)}</span></td>
          <td className="text-[10px] text-mq-muted">{r.sources.length} source(s) · reviewed {String(r.last_reviewed_at).slice(0, 10)}</td></tr>))}</tbody></table>}
    </div>
  );
}

function RelDetail({ rid, refresh, onEdit }) {
  const { api, timeZone, locale } = useWorkspace();
  const { data: r } = useQuery({ queryKey: ["sc-rel", rid], queryFn: async () => (await api.get(`/supply/relationships/${rid}`)).data });
  if (!r) return null;
  const review = async (archived) => { try { await api.post(`/supply/relationships/${rid}/review?archived=${archived}`); refresh(); toast.success(archived ? "Archived" : "Marked reviewed"); } catch (err) { toast.error(errorMessage(err)); } };
  return (
    <div className="space-y-1 rounded border border-mq-line p-2 text-xs" data-testid="rel-detail">
      <p className="font-medium">{r.source_name} → {r.target_name} · {label(REL, r.type)} · {label(STATUS, r.status)}</p>
      {r.review_reason && <p className="text-mq-warn" data-testid="rel-review-reason">{r.review_reason}</p>}
      <p>{r.description}</p>
      <p className="text-[10px] text-mq-muted">Effective {r.effective_date || "—"} · last reviewed {formatTimestamp(r.last_reviewed_at, timeZone, locale)}</p>
      {r.quantitative.map((x) => <p key={x.metric} data-testid="rel-quant">{x.metric.replaceAll("_", " ")}: {x.value} {x.unit} of {x.denominator} ({x.period}) — <span className="text-mq-warn">{x.label}</span></p>)}
      {!r.quantitative.length && <p className="text-[10px] text-mq-muted">No quantitative exposure recorded (not estimated).</p>}
      <p className="mq-eyebrow">Sources</p>
      {r.sources.length ? r.sources.map((s, i) => <p key={i}>{s.url ? <a href={s.url} target="_blank" rel="noopener noreferrer nofollow" className="text-mq-accent">{s.title}</a> : s.title} · {CLASS_LABELS[s.classification]} {s.excerpt && <span className="text-mq-muted">— {s.excerpt.slice(0, 200)}</span>}</p>)
        : <p className="text-mq-warn">No supporting source — not verified.</p>}
      <div className="flex flex-wrap gap-2 pt-1">
        <Button size="sm" variant="outline" className="h-7 text-xs" onClick={() => onEdit(r)} data-testid="rel-edit">Edit</Button>
        <Button size="sm" variant="outline" className="h-7 text-xs" onClick={() => review(false)} data-testid="rel-review">Mark reviewed</Button>
        <Button size="sm" variant="outline" className="h-7 text-xs" onClick={() => review(true)} data-testid="rel-archive">Archive</Button>
        <AddToResearch refType="supply_relation" refId={rid} testId="rel-add-research" /></div>
    </div>
  );
}

function Risks({ focal, risks, refresh }) {
  const { api } = useWorkspace();
  const blank = { category: "supplier_concentration", description: "", mechanism: "", assessment: "", limitations: "", relevant_date: "" };
  const [f, setF] = useState(blank);
  const [editing, setEditing] = useState(null);
  const [busy, setBusy] = useState(false);
  const add = async () => {
    setBusy(true);
    const body = { entity_id: focal, ...f, relevant_date: f.relevant_date || null };
    try { await (editing ? api.put(`/supply/risks/${editing}`, body) : api.post("/supply/risks", body)); refresh(); setF(blank); setEditing(null); } catch (err) { toast.error(errorMessage(err)); } finally { setBusy(false); }
  };
  return (
    <div className="space-y-2 text-xs" data-testid="supply-risks">
      <p className="mq-eyebrow">Supply chain risk research (owner assessments — no numerical scores)</p>
      {risks.map((r) => <div key={r.id} className="border-b border-mq-line/50 py-1" data-testid={`risk-${r.id}`}><b>{r.category.replaceAll("_", " ")}</b>: {r.description}{r.mechanism && ` · mechanism: ${r.mechanism}`}{r.assessment && ` · assessment: ${r.assessment}`}{r.limitations && <span className="text-mq-muted"> · limits: {r.limitations}</span>}
        {r.entity_id && <button type="button" onClick={() => { setEditing(r.id); setF({ category: r.category, description: r.description, mechanism: r.mechanism, assessment: r.assessment, limitations: r.limitations, relevant_date: r.relevant_date || "" }); }} className="ml-2 text-[11px] text-mq-accent" data-testid={`risk-edit-${r.id}`}>Edit</button>}</div>)}
      <div className="grid gap-2 md:grid-cols-6">
        <Pick value={f.category} onChange={(v) => setF({ ...f, category: v })} options={RISKS.map((k) => [k, k.replaceAll("_", " ")])} testId="risk-category" />
        {["description", "mechanism", "assessment", "limitations", "relevant_date"].map((k) => <Input key={k} value={f[k]} onChange={(e) => setF({ ...f, [k]: e.target.value })} placeholder={k} className="h-8 bg-mq-input text-xs" data-testid={`risk-${k}`} />)}
      </div>
      <Button size="sm" variant="outline" className="h-8 text-xs" disabled={!f.description || busy} onClick={add} data-testid="risk-add">{busy ? "Saving…" : editing ? "Save risk" : "Add risk"}</Button>
    </div>
  );
}

function Focal({ id, entities, setFocal }) {
  const { api } = useWorkspace();
  const qc = useQueryClient();
  const [status, setStatus] = useState("all");
  const [cls, setCls] = useState("all");
  const [depth, setDepth] = useState("1");
  const [sel, setSel] = useState(null);
  const [editRel, setEditRel] = useState(null);
  const [editEnt, setEditEnt] = useState(null);
  const qs = `?${status !== "all" ? `status=${status}&` : ""}${cls !== "all" ? `source_class=${cls}` : ""}`;
  const { data } = useQuery({ queryKey: ["sc-entity", id, qs], queryFn: async () => (await api.get(`/supply/entities/${id}/relationships${qs}`)).data });
  const graph = useQuery({ queryKey: ["sc-graph", id, depth, status, cls], queryFn: async () => (await api.get(`/supply/graph/${id}?depth=${depth}${status !== "all" ? `&status=${status}` : ""}${cls !== "all" ? `&source_class=${cls}` : ""}`)).data });
  const refresh = () => { qc.invalidateQueries({ queryKey: ["sc-entity", id] }); qc.invalidateQueries({ queryKey: ["sc-graph", id] }); qc.invalidateQueries({ queryKey: ["sc-rel"] }); };
  if (!data) return <p className="text-xs text-mq-muted">Loading…</p>;
  const e = data.entity;
  return (
    <section className="mq-panel space-y-3 p-3" data-testid="supply-focal">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>{editEnt ? <div className="flex flex-wrap gap-1" data-testid="entity-edit-form">
            <Input value={editEnt.name} onChange={(x) => setEditEnt({ ...editEnt, name: x.target.value })} className="h-8 w-48 bg-mq-input text-xs" data-testid="entity-edit-name" />
            <Input value={editEnt.description} onChange={(x) => setEditEnt({ ...editEnt, description: x.target.value })} placeholder="Description" className="h-8 w-64 bg-mq-input text-xs" data-testid="entity-edit-description" />
            <Button size="sm" className="h-8 text-xs" onClick={async () => { try { await api.put(`/supply/entities/${id}`, { kind: e.kind, instrument_id: e.instrument_id, aliases: e.aliases, linked_series: e.linked_series, ...editEnt }); setEditEnt(null); refresh(); qc.invalidateQueries({ queryKey: ["sc-entities"] }); } catch (err) { toast.error(errorMessage(err)); } }} data-testid="entity-edit-save">Save</Button>
            <Button size="sm" variant="outline" className="h-8 text-xs" onClick={() => setEditEnt(null)}>Cancel</Button></div>
          : <h2 className="text-base font-semibold" data-testid="focal-name">{e.name} <button type="button" onClick={() => setEditEnt({ name: e.name, description: e.description || "" })} className="text-[11px] font-normal text-mq-accent" data-testid="entity-edit">Edit</button></h2>}
          {e.description && <p className="text-[11px] text-mq-muted">{e.description}</p>}
          <p className="text-[10px] text-mq-muted">{label(KINDS, e.kind)}{e.instrument_id && <> · <Link to={`/assets?id=${e.instrument_id}`} className="text-mq-accent">asset profile</Link></>}</p></div>
        <div className="flex flex-wrap gap-2">
          <div className="w-40"><Pick value={status} onChange={setStatus} options={[["all", "All statuses"], ...STATUS]} testId="focal-filter-status" /></div>
          <div className="w-40"><Pick value={cls} onChange={setCls} options={[["all", "Any source type"], ...Object.entries(CLASS_LABELS)]} testId="focal-filter-source" /></div>
          <div className="w-32"><Pick value={depth} onChange={setDepth} options={[["1", "1 level"], ["2", "2 levels"]]} testId="focal-depth" /></div>
        </div>
      </div>
      <p className="text-[10px] text-mq-muted">{data.note}</p>
      {graph.data && <RelationshipGraph graph={graph.data} onSelectNode={(n) => n !== id && setFocal(n)} onSelectEdge={setSel} />}
      <div className="grid gap-3 md:grid-cols-2">
        <RelTable title="Upstream (relationships into this entity)" rows={data.upstream} focal={id} onSelect={setSel} testId="rel-upstream" />
        <RelTable title="Downstream (relationships from this entity)" rows={data.downstream} focal={id} onSelect={setSel} testId="rel-downstream" />
        <RelTable title="Geographic exposures" rows={data.geographic} focal={id} onSelect={setSel} testId="rel-geographic" />
        <RelTable title="Commodity dependencies" rows={data.commodity} focal={id} onSelect={setSel} testId="rel-commodity" />
        <RelTable title="Industry dependencies" rows={data.industry} focal={id} onSelect={setSel} testId="rel-industry" />
      </div>
      {sel && <RelDetail rid={sel} refresh={refresh} onEdit={setEditRel} />}
      {editRel ? <NewRelationship key={editRel.id} focal={id} entities={entities} initial={editRel} onCancel={() => setEditRel(null)} done={() => { setEditRel(null); refresh(); }} />
        : <NewRelationship focal={id} entities={entities} done={refresh} />}
      <Risks focal={id} risks={data.risks} refresh={refresh} />
    </section>
  );
}

export default function SupplyChainPage() {
  const { api } = useWorkspace();
  const qc = useQueryClient();
  const [params, setParams] = useSearchParams();
  const [q, setQ] = useState("");
  const { data } = useQuery({ queryKey: ["sc-entities", q], queryFn: async () => (await api.get(`/supply/entities?q=${encodeURIComponent(q)}`)).data });
  const all = useQuery({ queryKey: ["sc-entities", ""], queryFn: async () => (await api.get("/supply/entities")).data });
  const focal = params.get("entity");
  const setFocal = (id) => { qc.invalidateQueries({ queryKey: ["sc-entities"] }); setParams({ entity: id }); };
  return (
    <div className="space-y-3" data-testid="supply-chain-page">
      <PageHead eyebrow="Research" title="Supply Chain Intelligence" note="Owner-recorded, evidence-linked relationships. No commercial supply chain dataset is used; nothing is inferred from industry membership or price correlation.">
        <NewEntity onCreated={setFocal} />
      </PageHead>
      <div className="grid gap-3 lg:grid-cols-4">
        <aside className="mq-panel space-y-2 p-3 text-xs">
          <Input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search entities" className="h-8 bg-mq-input text-xs" data-testid="entity-search" />
          {!data?.items?.length ? <p className="text-mq-muted" data-testid="entities-empty">No entities yet. Add companies, regions, commodities or industries above.</p> : (
            <ul>{data.items.map((e) => <li key={e.id}><button type="button" onClick={() => setFocal(e.id)} className={`w-full py-0.5 text-left hover:text-mq-accent ${e.id === focal ? "text-mq-accent" : ""}`} data-testid={`entity-${e.id}`}>{e.name} <span className="text-[10px] text-mq-muted">{label(KINDS, e.kind)}</span></button></li>)}</ul>)}
        </aside>
        <div className="lg:col-span-3">{focal ? <Focal key={focal} id={focal} entities={all.data?.items || []} setFocal={setFocal} /> : <p className="mq-panel p-4 text-xs text-mq-muted">Select an entity to research its relationships.</p>}</div>
      </div>
    </div>
  );
}
