import { DATA_STATUSES } from "@/components/data/statuses";
import { StatusPill } from "@/components/data/DataBadge";

export function DataStatusLegend() {
  return (
    <section className="mq-panel p-4" data-testid="data-status-legend" aria-labelledby="legend-title">
      <h2 id="legend-title" className="text-sm font-semibold uppercase tracking-tight">Data status legend</h2>
      <p className="mt-1 text-xs text-mq-muted">Every financial observation in MarketIQ carries one of these labels, plus its source and timestamp. Labels use text and icons, not colour alone.</p>
      <dl className="mt-3 grid gap-x-6 gap-y-3 md:grid-cols-2">
        {Object.entries(DATA_STATUSES).map(([key, meta]) => (
          <div key={key} className="flex gap-3" data-testid={`legend-item-${key}`}>
            <dt className="w-24 shrink-0 pt-0.5"><StatusPill tone={meta.tone} icon={meta.icon} label={meta.label} /></dt>
            <dd className="text-xs leading-relaxed text-mq-muted">{meta.description}</dd>
          </div>
        ))}
      </dl>
    </section>
  );
}
