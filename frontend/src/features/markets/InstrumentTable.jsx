import { DataBadge, ProxyBadge } from "@/components/data/DataBadge";
import { useWorkspace } from "@/context/WorkspaceContext";
import { formatNumber, formatTimestamp } from "@/lib/format";

export const RATE_KINDS = ["yield", "spread"];
const digitsFor = (r) => (RATE_KINDS.includes(r.kind) ? 2 : r.kind === "fx" ? 4 : (r.value ?? 0) >= 1000 ? 1 : 2);

export function ChangeCell({ ch, kind, locale, testId }) {
  if (!ch) return <span className="text-mq-muted" title="No comparable observation for this period" data-testid={testId}>n/a</span>;
  const rate = RATE_KINDS.includes(kind);
  const v = rate ? ch.bp : ch.pct;
  if (v === null || v === undefined) return <span className="text-mq-muted" data-testid={testId}>n/a</span>;
  const tone = v > 0 ? "text-mq-pos" : v < 0 ? "text-mq-neg" : "text-mq-muted";
  return <span className={`mq-num ${tone}`} title={`vs ${ch.base_date}`} data-testid={testId}>{v > 0 ? "+" : ""}{formatNumber(v, locale, rate ? 1 : 2)}{rate ? " bp" : "%"}</span>;
}

export function InstrumentTable({ rows, selected = [], onSelect, compact = false }) {
  const { locale, timeZone } = useWorkspace();
  const cols = compact ? ["1D"] : ["1D", "1W", "1M", "YTD", "1Y"];
  return (
    <div className="overflow-x-auto">
      <table className="w-full text-xs" data-testid="instrument-table">
        <thead className="text-left text-[10px] uppercase tracking-[0.06em] text-mq-muted">
          <tr className="border-b border-mq-line">
            <th className="py-1.5 pr-2 font-medium">Instrument</th><th className="pr-2 text-right font-medium">Latest</th>
            {cols.map((c) => <th key={c} className="pr-2 text-right font-medium">{c}</th>)}
            {!compact && <th className="pr-2 font-medium">Source · as of</th>}<th className="font-medium">Status</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((r) => (
            <tr key={r.id} onClick={() => onSelect?.(r.id)} className={`border-b border-mq-line/60 last:border-0 ${onSelect ? "cursor-pointer hover:bg-mq-hover" : ""} ${selected.includes(r.id) ? "bg-mq-accent/10" : ""}`} data-testid={`instrument-row-${r.id}`}>
              <td className="py-1.5 pr-2">
                <div className="flex flex-wrap items-center gap-1.5"><span className="text-mq-text">{r.name}</span>
                  {r.is_proxy && <ProxyBadge target={r.proxy_for} instrument={r.symbol} testId={`proxy-${r.id}`} />}
                  {r.series_notes?.length > 0 && <span className="text-[10px] text-mq-warn" title={r.series_notes.join(" ")} data-testid={`series-note-${r.id}`}>Data limitation</span>}</div>
                {!compact && r.series_notes?.map((n) => <p key={n} className="text-[10px] text-mq-warn">{n}</p>)}
                {!compact && <p className="text-[10px] text-mq-muted">{r.base_currency ? `Base ${r.base_currency} · quote ${r.quote_currency} · ` : ""}{r.unit}{r.note ? ` · ${r.note}` : ""}</p>}
              </td>
              <td className="mq-num pr-2 text-right" data-testid={`instrument-value-${r.id}`}>
                {r.value != null ? formatNumber(r.value, locale, digitsFor(r)) : "—"}{RATE_KINDS.includes(r.kind) && r.value != null ? "%" : ""}
                {r.quote && <span className="block text-[10px] text-amber-500" title={r.quote.note}>{formatNumber(r.quote.price, locale, 2)} intraday</span>}
              </td>
              {cols.map((c) => <td key={c} className="pr-2 text-right"><ChangeCell ch={r.changes?.[c]} kind={r.kind} locale={locale} testId={`instrument-chg-${c}-${r.id}`} /></td>)}
              {!compact && <td className="pr-2 text-[10px] text-mq-muted">{r.source} · {r.last_date || "—"}{r.retrieved_at ? ` · retrieved ${formatTimestamp(r.retrieved_at, timeZone, locale)}` : ""}
                {r.last_error && <span className="block text-mq-neg">Last error: {r.last_error}</span>}{r.provider_warning && <span className="block text-mq-warn">{r.provider_warning}</span>}</td>}
              <td><DataBadge status={r.status} testId={`instrument-status-${r.id}`} /></td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
