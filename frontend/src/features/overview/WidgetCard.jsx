import { useSortable } from "@dnd-kit/sortable";
import { CSS } from "@dnd-kit/utilities";
import { GripVertical, EyeOff, ChevronLeft, ChevronRight } from "lucide-react";
import { DataBadge, ProxyBadge } from "@/components/data/DataBadge";
import { SystemStatusBody } from "@/features/overview/SystemStatusBody";
import { TopStoriesBody } from "@/features/overview/TopStoriesBody";
import { TopThemesBody } from "@/features/themes/TopThemesBody";
import { MarketWidgetBody } from "@/features/markets/MarketWidgetBody";
import { WatchlistWidget } from "@/features/research/WatchlistWidget";
import { BriefingWidget } from "@/features/briefings/BriefingWidget";

function MetaRow({ label, value }) {
  return (
    <div className="flex items-center gap-1">
      <span className="mq-eyebrow">{label}</span>
      <span className="mq-num text-[11px] text-mq-muted">{value}</span>
    </div>
  );
}

function EmptyBody({ id, def }) {
  return (
    <div className="flex flex-1 flex-col justify-between gap-3" data-testid={`empty-state-${id}`}>
      <div>
        <p className="text-sm text-mq-text">No data — scheduled for Phase {def.phase}</p>
        <p className="mt-1 text-xs leading-relaxed text-mq-muted">{def.note}</p>
        {def.proxy && (
          <div className="mt-2 flex items-center gap-2 text-[11px] text-mq-muted">
            <span>Label preview:</span><ProxyBadge target={def.proxy.target} instrument={def.proxy.instrument} testId={`proxy-preview-${id}`} />
          </div>
        )}
      </div>
      <div className="flex flex-wrap items-center gap-x-3 gap-y-1 border-t border-mq-line pt-2">
        <DataBadge status="missing" testId={`widget-status-${id}`} />
        <MetaRow label="Source" value={def.source} />
        <MetaRow label="As of" value="—" />
        <MetaRow label="Ccy" value="—" />
        <MetaRow label="Mkt" value="—" />
      </div>
    </div>
  );
}

export function WidgetCard({ id, def, index, total, onHide, onMove }) {
  const { attributes, listeners, setNodeRef, transform, transition, isDragging } = useSortable({ id });
  const style = { transform: CSS.Transform.toString(transform), transition };
  return (
    <section ref={setNodeRef} style={style} data-testid={`dashboard-widget-${id}`} aria-label={def.title}
      className={`mq-panel mq-fade-in flex min-h-[176px] flex-col p-3 ${def.wide ? "md:col-span-2" : ""} ${isDragging ? "z-10 opacity-80 ring-1 ring-mq-accent" : ""}`}>
      <header className="mb-2 flex items-center gap-1.5">
        <button type="button" className="cursor-grab rounded-[2px] p-0.5 text-mq-muted hover:bg-mq-hover hover:text-mq-text active:cursor-grabbing"
          aria-label={`Drag ${def.title}`} data-testid={`drag-widget-btn-${id}`} {...attributes} {...listeners}>
          <GripVertical className="h-3.5 w-3.5" />
        </button>
        <h2 className="truncate text-xs font-semibold uppercase tracking-tight">{def.title}</h2>
        <span className="font-mono text-[9px] text-mq-muted">{def.live ? "ACTIVE" : `P${def.phase}`}</span>
        <div className="ml-auto flex items-center">
          <button type="button" disabled={index === 0} onClick={() => onMove(id, -1)} aria-label={`Move ${def.title} earlier`}
            className="rounded-[2px] p-0.5 text-mq-muted hover:bg-mq-hover hover:text-mq-text disabled:opacity-30" data-testid={`move-widget-left-btn-${id}`}>
            <ChevronLeft className="h-3.5 w-3.5" />
          </button>
          <button type="button" disabled={index === total - 1} onClick={() => onMove(id, 1)} aria-label={`Move ${def.title} later`}
            className="rounded-[2px] p-0.5 text-mq-muted hover:bg-mq-hover hover:text-mq-text disabled:opacity-30" data-testid={`move-widget-right-btn-${id}`}>
            <ChevronRight className="h-3.5 w-3.5" />
          </button>
          <button type="button" onClick={() => onHide(id)} aria-label={`Hide ${def.title}`}
            className="rounded-[2px] p-0.5 text-mq-muted hover:bg-mq-hover hover:text-mq-text" data-testid={`hide-widget-btn-${id}`}>
            <EyeOff className="h-3.5 w-3.5" />
          </button>
        </div>
      </header>
      {def.body === "briefing" ? <BriefingWidget /> : def.body === "watchlist" ? <WatchlistWidget /> : def.body === "market" ? <MarketWidgetBody id={id} /> : def.body === "top_stories" ? <TopStoriesBody /> : def.body === "top_themes" ? <TopThemesBody /> : def.live ? <SystemStatusBody /> : <EmptyBody id={id} def={def} />}
    </section>
  );
}
