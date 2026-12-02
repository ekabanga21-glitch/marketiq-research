import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";
import { DATA_STATUSES } from "@/components/data/statuses";

const pill = "inline-flex items-center gap-1 rounded-[3px] border px-1.5 py-[1px] font-mono text-[10px] font-medium uppercase tracking-[0.06em] whitespace-nowrap";

export function StatusPill({ tone, icon: Icon, label, testId }) {
  return (
    <span className={`${pill} ${tone}`} data-testid={testId}>
      {Icon && <Icon className="h-3 w-3" aria-hidden="true" />}
      {label}
    </span>
  );
}

export function DataBadge({ status, testId }) {
  const meta = DATA_STATUSES[status] || DATA_STATUSES.missing;
  return (
    <Tooltip>
      <TooltipTrigger asChild>
        <span tabIndex={0}><StatusPill tone={meta.tone} icon={meta.icon} label={meta.label} testId={testId || `data-badge-${status}`} /></span>
      </TooltipTrigger>
      <TooltipContent className="max-w-xs text-xs">{meta.description}</TooltipContent>
    </Tooltip>
  );
}

export function ProxyBadge({ target, instrument, testId = "proxy-badge" }) {
  const meta = DATA_STATUSES.proxy;
  return (
    <Tooltip>
      <TooltipTrigger asChild>
        <span tabIndex={0} aria-label={`Proxy for ${target} via ${instrument}`}>
          <StatusPill tone={meta.tone} icon={meta.icon} label={`Proxy · ${instrument}`} testId={testId} />
        </span>
      </TooltipTrigger>
      <TooltipContent className="max-w-xs text-xs">Proxy for {target} via {instrument}. {meta.description}</TooltipContent>
    </Tooltip>
  );
}
