import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { StatusPill } from "@/components/data/DataBadge";
import { useWorkspace } from "@/context/WorkspaceContext";
import { formatTimestamp } from "@/lib/format";
import { EVOLUTION } from "@/features/themes/ThemeCard";

export function TopThemesBody() {
  const { api, timeZone, locale } = useWorkspace();
  const { data, isError } = useQuery({ queryKey: ["themes", { period: "week" }], queryFn: async () => (await api.get("/themes", { params: { period: "week" } })).data });
  const run = data?.run;
  return (
    <div className="flex flex-1 flex-col justify-between gap-2" data-testid="top-themes-body">
      {isError && <p className="text-xs text-mq-neg">Could not load themes.</p>}
      {data && !run?.themes?.length && <p className="text-xs text-mq-muted" data-testid="top-themes-empty">No weekly themes generated yet. Analyse events in the News Center, then generate themes.</p>}
      {run?.themes?.length > 0 && (
        <ul className="space-y-1.5">
          {run.themes.slice(0, 5).map((t) => {
            const ev = EVOLUTION[t.evolution] || EVOLUTION.insufficient_history;
            return (
              <li key={t.name} className="flex items-start gap-2 text-xs" data-testid="top-theme-item">
                <StatusPill tone={ev.tone} label={ev.label} />
                <span className="flex-1"><span className="text-mq-text">{t.name}</span><span className="mq-num ml-1 text-[10px] text-mq-muted">relevance {t.relevance_score} · {t.unique_events} events</span></span>
              </li>
            );
          })}
        </ul>
      )}
      <div className="flex flex-wrap items-center gap-x-3 border-t border-mq-line pt-2 text-[11px] text-mq-muted">
        <span className="mq-eyebrow">AI-derived themes · weekly</span>
        {run && <span className="mq-num">Generated {formatTimestamp(run.generated_at, timeZone, locale)} · coverage {data.coverage.coverage_pct}%</span>}
        <Link to="/themes" className="text-mq-accent hover:underline" data-testid="top-themes-open">Open Market Themes</Link>
      </div>
    </div>
  );
}
