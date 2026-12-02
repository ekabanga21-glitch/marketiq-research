import { useState } from "react";
import { ChevronDown, ExternalLink } from "lucide-react";
import { StatusPill } from "@/components/data/DataBadge";
import { useWorkspace } from "@/context/WorkspaceContext";
import { formatTimestamp } from "@/lib/format";

export const EVOLUTION = {
  emerging: { label: "Emerging", tone: "text-amber-500 border-amber-500/40 bg-amber-500/10" },
  accelerating: { label: "Accelerating", tone: "text-emerald-500 border-emerald-500/40 bg-emerald-500/10" },
  established: { label: "Established", tone: "text-blue-500 border-blue-500/40 bg-blue-500/10" },
  fading: { label: "Fading", tone: "text-slate-400 border-slate-400/40 bg-slate-400/10" },
  structural: { label: "Structural", tone: "text-mq-accent border-mq-accent/40 bg-mq-accent/10" },
  insufficient_history: { label: "Insufficient History", tone: "text-slate-400 border-slate-400/40 bg-slate-400/10" },
};

const L = ({ title, items }) => (items?.length ? <div><p className="mq-eyebrow">{title}</p><ul className="text-xs">{items.map((x) => <li key={x}>– {x}</li>)}</ul></div> : null);

function ThemeCard({ t, i }) {
  const { timeZone, locale } = useWorkspace();
  const [open, setOpen] = useState(i === 0);
  const ev = EVOLUTION[t.evolution] || EVOLUTION.insufficient_history;
  return (
    <article className="mq-panel p-3" data-testid={`theme-card-${i}`}>
      <button type="button" className="flex w-full items-start justify-between gap-2 text-left" onClick={() => setOpen((o) => !o)} data-testid={`theme-toggle-${i}`}>
        <div>
          <div className="flex flex-wrap items-center gap-1.5">
            <StatusPill tone={ev.tone} label={ev.label} />
            <span className="mq-num font-mono text-[10px] text-mq-accent" data-testid={`theme-relevance-${i}`}>Relevance {t.relevance_score}</span>
            <span className="font-mono text-[10px] uppercase text-mq-muted">Evidence {t.evidence_strength} · {t.unique_events} unique event(s)</span>
          </div>
          <h3 className="mt-1 text-sm font-semibold" data-testid={`theme-name-${i}`}>{t.name}</h3>
          <p className="text-xs text-mq-muted">{t.description}</p>
        </div>
        <ChevronDown className={`mt-1 h-4 w-4 shrink-0 transition-transform ${open ? "rotate-180" : ""}`} />
      </button>
      {open && (
        <div className="mt-2 space-y-2 border-t border-mq-line pt-2">
          <div><p className="mq-eyebrow">Why it matters (AI interpretation)</p><p className="text-xs">{t.why_it_matters}</p></div>
          <p className="mq-num text-[11px] text-mq-muted">First observed {formatTimestamp(t.first_observed, timeZone, locale)} · most recent {formatTimestamp(t.last_observed, timeZone, locale)}</p>
          <p className="text-[11px] text-mq-muted">Evolution basis: {t.evolution_basis} Relevance basis: {t.relevance_basis}.</p>
          {[...t.companies, ...t.sectors, ...t.industries, ...t.regions].length > 0 && <p className="text-xs"><span className="mq-eyebrow">Relevant </span>{[...t.companies, ...t.sectors, ...t.industries, ...t.regions].join(" · ")}</p>}
          <L title="Potential financial and economic implications" items={t.implications} />
          <L title="Uncertainties" items={t.uncertainties} />
          <L title="Counterarguments" items={t.counterarguments} />
          <L title="Developments and metrics to monitor" items={t.monitor} />
          <div data-testid={`theme-events-${i}`}><p className="mq-eyebrow">Supporting events</p>
            <ul className="text-xs">{t.supporting_events.map((e) => <li key={e.id}>– {e.headline} <span className="mq-num text-[10px] text-mq-muted">(materiality {e.materiality})</span></li>)}</ul></div>
          <div data-testid={`theme-sources-${i}`}><p className="mq-eyebrow">Original sources</p>
            <ul className="text-xs">{t.sources.map((s) => <li key={s.id}><a href={s.url} target="_blank" rel="noopener noreferrer nofollow" className="hover:text-mq-accent">{s.publisher}: {s.headline} <ExternalLink className="inline h-3 w-3" /></a></li>)}</ul></div>
        </div>
      )}
    </article>
  );
}

export function ThemeList({ themes }) {
  return <div className="space-y-2" data-testid="themes-list">{themes.map((t, i) => <ThemeCard key={t.name} t={t} i={i} />)}</div>;
}
