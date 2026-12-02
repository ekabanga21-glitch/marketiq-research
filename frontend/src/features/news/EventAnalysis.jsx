import { toast } from "sonner";
import { useQueryClient } from "@tanstack/react-query";
import { Sparkles } from "lucide-react";
import { Button } from "@/components/ui/button";
import { StatusPill } from "@/components/data/DataBadge";
import { useWorkspace } from "@/context/WorkspaceContext";
import { errorMessage } from "@/lib/api";
import { formatTimestamp } from "@/lib/format";
import { AI_STATUS, DIRECTION, QUALITY, pretty } from "@/features/news/quality";

export function AiBadge({ ai, testId }) {
  const st = AI_STATUS[ai?.status] || AI_STATUS.not_analyzed;
  return (
    <span className="inline-flex items-center gap-1" data-testid={testId}>
      <StatusPill tone={st.tone} label={st.label} />
      {ai?.status === "analyzed" && <span className="mq-num font-mono text-[10px] text-mq-accent">AI materiality {ai.materiality}</span>}
      {ai?.outdated && <span className="font-mono text-[9px] uppercase text-mq-warn">New evidence</span>}
    </span>
  );
}

export async function requestAnalysis(api, qc, ids, force = false) {
  try {
    await api.post("/ai/analyze", { event_ids: ids, force });
    toast.success(`Analysis queued for ${ids.length} event(s)`);
    qc.invalidateQueries({ queryKey: ["news"] });
  } catch (err) { toast.error(errorMessage(err)); }
}

function List({ title, items, testId }) {
  if (!items?.length) return null;
  return <div data-testid={testId}><p className="mq-eyebrow">{title}</p><ul className="mt-0.5 space-y-0.5 text-xs">{items.map((x) => <li key={x}>– {x}</li>)}</ul></div>;
}

export function EventAnalysis({ event, analysis, sourceIndex }) {
  const { api, timeZone, locale } = useWorkspace();
  const qc = useQueryClient();
  const ai = event.ai || {};
  const o = analysis?.output;
  const refs = (ids) => ids.map((s) => sourceIndex[o.source_refs?.[s]] ?? s).join(", ");
  return (
    <div className="rounded-[3px] border border-mq-line p-3" data-testid="event-ai-analysis">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <span className="inline-flex items-center gap-1.5 text-xs font-semibold"><Sparkles className="h-3.5 w-3.5 text-mq-accent" />AI analysis</span>
        <Button size="sm" variant="secondary" className="h-7 text-xs" disabled={ai.status === "pending"} data-testid="event-analyze-button"
          onClick={() => requestAnalysis(api, qc, [event.id], !!o)}>{ai.status === "pending" ? "Analyzing…" : o ? "Re-analyze" : "Analyze"}</Button>
      </div>
      <div className="mt-1"><AiBadge ai={ai} testId="event-ai-status" /></div>
      {ai.error && <p className="mt-1 text-[11px] text-mq-neg" data-testid="event-ai-error">Last attempt: {ai.error}</p>}
      {!o && ai.status !== "pending" && <p className="mt-1 text-[11px] text-mq-muted">Not analysed. Nothing is sent to the AI provider until you press Analyze.</p>}
      {o?.insufficient_evidence && (
        <p className="mt-2 text-xs text-mq-muted" data-testid="event-ai-insufficient">Insufficient evidence for analysis. {o.evidence_limitations}</p>
      )}
      {o && !o.insufficient_evidence && (
        <div className="mt-2 space-y-2">
          <p className="text-sm" data-testid="event-ai-summary">{o.summary}</p>
          <p className="mq-num text-[11px] text-mq-muted">{ai.model} · {ai.prompt_version} · {formatTimestamp(ai.analyzed_at, timeZone, locale)} · novelty {o.novelty} · evidence {o.evidence_quality} · speculation {o.speculation_level}</p>
          <div className="text-xs" data-testid="event-ai-materiality">
            <span className="font-medium">Materiality {o.materiality_score}/100</span> <span className="text-mq-muted">(analytical heuristic, not a probability or measured market impact)</span>
            <p className="text-mq-muted">{o.materiality_explanation}</p>
            {o.ai_quality && <p className="mt-0.5">AI classification: <StatusPill tone={QUALITY[o.ai_quality].tone} label={QUALITY[o.ai_quality].label} /> <span className="text-mq-muted">{o.classification_reasons.join("; ")}</span></p>}
          </div>
          {o.confirmed_facts.length > 0 && <div data-testid="event-ai-facts"><p className="mq-eyebrow">Facts supported by sources</p>
            <ul className="mt-0.5 space-y-0.5 text-xs">{o.confirmed_facts.map((f) => <li key={f.statement}>– {f.statement} <span className="font-mono text-[10px] text-mq-muted">[{pretty(f.statement_type)} · {refs(f.source_ids)}]</span></li>)}</ul></div>}
          {o.why_it_matters && <div><p className="mq-eyebrow">Why it matters (AI interpretation)</p><p className="text-xs">{o.why_it_matters}</p></div>}
          {(o.companies.length > 0 || o.sectors.length > 0) && <p className="text-xs" data-testid="event-ai-entities"><span className="mq-eyebrow">Affected </span>
            {o.companies.map((c) => `${c.name}${c.ticker ? ` (${c.ticker})` : ""}`).concat(o.sectors, o.industries, o.asset_classes, o.regions).join(" · ")}</p>}
          <List title="Transmission channels" items={o.transmission_channels} testId="event-ai-channels" />
          {o.implications.length > 0 && <div data-testid="event-ai-implications"><p className="mq-eyebrow">Potential implications</p>
            <ul className="mt-0.5 space-y-1 text-xs">{o.implications.map((i) => <li key={i.entity + i.rationale}><span className={DIRECTION[i.direction]}>{i.direction}</span> · {i.entity} · {i.horizon}-term{i.drivers.length ? ` · ${i.drivers.map(pretty).join(", ")}` : ""}<span className="block text-mq-muted">{i.rationale} <span className="font-mono text-[10px]">[{pretty(i.basis)}]</span></span></li>)}</ul></div>}
          {o.industry_links.length > 0 && <List title="Industry / supply-chain links (evidence cited)" items={o.industry_links.map((l) => `${l.link_type}: ${l.description} [${refs(l.evidence_source_ids)}]`)} testId="event-ai-links" />}
          <List title="Uncertainties" items={o.uncertainties} testId="event-ai-uncertainties" />
          <List title="Counterarguments / alternative interpretations" items={o.counterarguments} testId="event-ai-counter" />
          <List title="What to monitor" items={o.monitor} testId="event-ai-monitor" />
          <p className="text-[11px] text-mq-muted" data-testid="event-ai-limitations">Supporting sources: {refs(o.supporting_source_ids)}. Evidence limitations: {o.evidence_limitations}</p>
        </div>
      )}
    </div>
  );
}
