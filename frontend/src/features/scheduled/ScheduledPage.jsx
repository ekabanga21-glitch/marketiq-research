import { Link } from "react-router-dom";
import { CalendarClock } from "lucide-react";
import { ROADMAP } from "@/app/navigation";

export default function ScheduledPage({ item, notFound }) {
  if (notFound) {
    return (
      <div className="mq-panel max-w-xl p-6" data-testid="not-found-view">
        <h1 className="text-lg font-semibold">Page not found</h1>
        <Link to="/" className="mt-2 inline-block text-sm text-mq-accent hover:underline" data-testid="not-found-home-link">Back to Overview</Link>
      </div>
    );
  }
  const phase = ROADMAP.find((r) => r.phase === item.phase);
  return (
    <div className="max-w-3xl space-y-4" data-testid={`scheduled-view-${item.key}`}>
      <div>
        <p className="mq-eyebrow">Module · Scheduled</p>
        <h1 className="mt-1 text-xl font-semibold tracking-tight sm:text-2xl">{item.label}</h1>
      </div>
      <div className="mq-panel p-5">
        <div className="flex items-center gap-2">
          <CalendarClock className="h-4 w-4 text-mq-accent" aria-hidden="true" />
          <span className="text-sm font-medium" data-testid="scheduled-phase-label">Scheduled for Phase {item.phase}</span>
          <span className="text-xs text-mq-muted">— {phase?.title}</span>
        </div>
        <p className="mt-3 text-xs text-mq-muted">This module is not built yet. It has no actions or data until its phase is approved and implemented.</p>
        <p className="mq-eyebrow mt-5">Planned scope (from the master specification)</p>
        <ul className="mt-2 space-y-1.5" data-testid="scheduled-scope-list">
          {item.scope.map((s) => (
            <li key={s} className="flex gap-2 text-sm text-mq-text"><span className="mt-2 h-1 w-1 shrink-0 rounded-full bg-mq-muted" aria-hidden="true" />{s}</li>
          ))}
        </ul>
      </div>
    </div>
  );
}
