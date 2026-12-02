import { Link } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { useWorkspace } from "@/context/WorkspaceContext";
import { formatNumber } from "@/lib/format";
import { useWatchlists } from "@/features/research/WatchlistsPage";

export function WatchlistWidget() {
  const { api, locale } = useWorkspace();
  const { data } = useWatchlists();
  const ports = useQuery({ queryKey: ["portfolios"], queryFn: async () => (await api.get("/portfolios")).data });
  const items = (data?.items || []).flatMap((w) => w.items.map((i) => ({ ...i, list: w.name })));
  const upcoming = items.filter((i) => i.next_earnings).sort((a, b) => (a.next_earnings.date < b.next_earnings.date ? -1 : 1)).slice(0, 4);
  return (
    <div className="flex flex-1 flex-col justify-between gap-2 text-xs" data-testid="widget-body-watchlist">
      {!items.length ? <p className="text-mq-muted">No watchlist instruments yet.</p> : (
        <ul className="space-y-0.5">{items.slice(0, 6).map((i) => <li key={i.list + i.instrument_id} className="flex justify-between gap-2"><Link to={`/assets?id=${i.instrument_id}`} className="truncate hover:text-mq-accent">{i.symbol} · {i.name}</Link>
          <span className="mq-num shrink-0 text-mq-muted">{i.change_1d?.pct != null ? `${formatNumber(i.change_1d.pct, locale, 2)}%` : "n/a"} · {i.recent_news} news</span></li>)}</ul>)}
      {upcoming.length > 0 && <p className="text-[11px]">Upcoming earnings (provider-estimated): {upcoming.map((i) => `${i.symbol} ${i.next_earnings.date}`).join(" · ")}</p>}
      <div className="border-t border-mq-line pt-1.5 text-[10px] text-mq-muted">{data?.items?.length || 0} watchlists · {ports.data?.items?.length || 0} model portfolios · <Link to="/watchlists" className="text-mq-accent">Open</Link></div>
    </div>
  );
}
