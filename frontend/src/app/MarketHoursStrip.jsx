import { useEffect, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Clock3, MoonStar, Sun, Coffee, Sunrise, CircleHelp } from "lucide-react";
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";
import { useWorkspace } from "@/context/WorkspaceContext";
import { formatTimestamp } from "@/lib/format";

const STATUS = {
  open: { icon: Sun, tone: "text-mq-pos" },
  extended: { icon: Sunrise, tone: "text-mq-warn" },
  break: { icon: Coffee, tone: "text-mq-warn" },
  closed: { icon: MoonStar, tone: "text-mq-muted" },
  unavailable: { icon: CircleHelp, tone: "text-mq-warn" },
};

const localTime = (now, tz) =>
  new Intl.DateTimeFormat("en-GB", { timeZone: tz, hour: "2-digit", minute: "2-digit", hour12: false }).format(now);

function countdown(iso, now) {
  const mins = Math.max(0, Math.round((new Date(iso) - now) / 60000));
  const d = Math.floor(mins / 1440), h = Math.floor((mins % 1440) / 60), m = mins % 60;
  return d ? `${d}d${h}h` : h ? `${h}h${String(m).padStart(2, "0")}` : `${m}m`;
}

function MarketChip({ m, now, timeZone, locale, stale }) {
  const meta = STATUS[m.status] || STATUS.closed;
  const Icon = meta.icon;
  const next = m.next_event;
  const verb = !next ? "Next" : next.type === "close" ? "Closes" : next.type === "break" ? "Breaks" : "Opens";
  return (
    <Tooltip>
      <TooltipTrigger asChild>
        <div tabIndex={0} className={`flex shrink-0 items-center gap-1.5 border-r border-mq-line px-3 last:border-r-0 ${stale ? "opacity-50" : ""}`} data-testid={`market-chip-${m.id}`}>
          <span className="text-[11px] font-medium text-mq-text"><span className="2xl:hidden">{m.short}</span><span className="hidden 2xl:inline">{m.name}</span></span>
          <span className="mq-num text-[11px] text-mq-muted" data-testid={`market-local-time-${m.id}`}>{localTime(now, m.timezone)}</span>
          <span className={`inline-flex items-center gap-1 font-mono text-[10px] font-semibold uppercase ${meta.tone}`} data-testid={`market-status-${m.id}`}>
            <Icon className="h-3 w-3" aria-hidden="true" />{m.status_label}
          </span>
          {m.session_label && <span className="hidden text-[10px] text-mq-muted 2xl:inline" data-testid={`market-session-${m.id}`}>{m.session_label}</span>}
          {m.early_close && <span className="font-mono text-[9px] uppercase text-mq-warn">Early close</span>}
          <span className="mq-num hidden text-[10px] text-mq-muted md:inline" data-testid={`market-next-${m.id}`}>{next ? `${verb} ${countdown(next.at, now)}` : "Next: n/a"}</span>
        </div>
      </TooltipTrigger>
      <TooltipContent className="max-w-xs space-y-1 text-xs">
        <p className="font-medium">{m.exchange} · {m.timezone}</p>
        <p>Status: {m.status_label}{m.session_label ? ` — ${m.session_label}` : ""}{m.closed_reason ? ` (${m.closed_reason})` : ""}</p>
        <p>{next ? `${verb}: ${formatTimestamp(next.at, timeZone, locale)}` : "Next session: not in the published exchange calendar yet"}</p>
        {m.regular_open && <p>Today's regular session: {formatTimestamp(m.regular_open, m.timezone, locale, { year: undefined, month: undefined, day: undefined })} – {formatTimestamp(m.regular_close, m.timezone, locale, { year: undefined, month: undefined, day: undefined })}</p>}
        <p className="opacity-80">{m.notes}</p>
        <p className="opacity-80">Scheduled status — not live exchange verification.</p>
      </TooltipContent>
    </Tooltip>
  );
}

export function MarketHoursStrip() {
  const { api, timeZone, locale } = useWorkspace();
  const [now, setNow] = useState(new Date());
  const { data, isError, isLoading, refetch } = useQuery({ queryKey: ["market-hours"], queryFn: async () => (await api.get("/markets/hours")).data, refetchInterval: 60000 });

  useEffect(() => { const t = setInterval(() => setNow(new Date()), 15000); return () => clearInterval(t); }, []);
  useEffect(() => {
    if (data?.markets?.some((m) => m.next_event && new Date(m.next_event.at) <= now)) refetch();
  }, [now, data, refetch]);

  return (
    <div className="flex h-7 shrink-0 items-center overflow-x-auto border-b border-mq-line bg-mq-sidebar" data-testid="market-hours-strip" aria-label="Scheduled market hours">
      <Tooltip>
        <TooltipTrigger asChild>
          <span tabIndex={0} className="mq-eyebrow flex shrink-0 items-center gap-1 px-3" data-testid="market-hours-basis">
            <Clock3 className="h-3 w-3" aria-hidden="true" />Scheduled hours
          </span>
        </TooltipTrigger>
        <TooltipContent className="max-w-xs text-xs">{data ? `${data.disclaimer} Source: ${data.source}.` : "Loading…"}</TooltipContent>
      </Tooltip>
      {isLoading && <span className="px-3 text-[11px] text-mq-muted" data-testid="market-hours-loading">Loading schedules…</span>}
      {isError && (
        <span className="px-3 font-mono text-[10px] uppercase text-mq-neg" data-testid="market-hours-error">
          {data ? `Stale — refresh failed, last computed ${formatTimestamp(data.computed_at, timeZone, locale)}` : "Market hours unavailable"}
        </span>
      )}
      {data?.markets?.map((m) => <MarketChip key={m.id} m={m} now={now} timeZone={timeZone} locale={locale} stale={isError} />)}
    </div>
  );
}
