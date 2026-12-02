import { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { DataBadge } from "@/components/data/DataBadge";
import { useWorkspace } from "@/context/WorkspaceContext";
import { errorMessage } from "@/lib/api";
import { formatNumber } from "@/lib/format";
import { CollectButton, PageHead } from "@/features/markets/MarketsPage";

export function useWatchlists() {
  const { api } = useWorkspace();
  return useQuery({ queryKey: ["watchlists"], queryFn: async () => (await api.get("/watchlists")).data });
}

function Watchlist({ wl }) {
  const { api, locale } = useWorkspace();
  const qc = useQueryClient();
  const [tag, setTag] = useState("");
  const call = async (fn) => { try { await fn(); qc.invalidateQueries({ queryKey: ["watchlists"] }); } catch (err) { toast.error(errorMessage(err)); } };
  const items = wl.items.filter((i) => !tag || i.tags.includes(tag) || i.asset_class === tag || i.sector === tag);
  return (
    <section className="mq-panel p-3" data-testid={`watchlist-${wl.id}`}>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="text-sm font-semibold">{wl.name} <span className="text-[10px] uppercase text-mq-muted">priority {wl.priority}</span></p>
        <div className="flex gap-2">
          <Input value={tag} onChange={(e) => setTag(e.target.value)} placeholder="Filter: tag / asset class / sector" className="h-7 w-52 bg-mq-input text-xs" data-testid={`watchlist-filter-${wl.id}`} />
          <Button size="sm" variant="ghost" className="h-7 text-xs" onClick={() => call(() => api.put(`/watchlists/${wl.id}`, { name: wl.name, priority: wl.priority === "high" ? "normal" : "high" }))} data-testid={`watchlist-priority-${wl.id}`}>Toggle high priority</Button>
          <Button size="sm" variant="ghost" className="h-7 text-xs text-mq-neg" onClick={() => window.confirm(`Delete ${wl.name}?`) && call(() => api.delete(`/watchlists/${wl.id}`))} data-testid={`watchlist-delete-${wl.id}`}>Delete</Button>
        </div>
      </div>
      {!items.length ? <p className="mt-2 text-xs text-mq-muted">No instruments. Add them from Asset Explorer.</p> : (
        <table className="mt-2 w-full text-xs"><thead className="text-[10px] uppercase text-mq-muted"><tr><th className="text-left">Instrument</th><th className="text-right">Latest</th><th className="text-right">1D</th><th>Status</th><th>News</th><th>Next earnings</th><th>Research</th><th>Tags / note</th><th /></tr></thead>
          <tbody>{items.map((i) => (
            <tr key={i.instrument_id} className="border-t border-mq-line/60" data-testid={`watchlist-item-${i.instrument_id}`}>
              <td className="py-1"><Link to={`/assets?id=${i.instrument_id}`} className="hover:text-mq-accent">{i.name}</Link> <span className="font-mono text-[10px] text-mq-muted">{i.symbol} · {i.asset_class}</span></td>
              <td className="mq-num text-right">{i.quote ? formatNumber(i.quote.price, locale, 2) : i.value != null ? formatNumber(i.value, locale, 2) : "—"}</td>
              <td className="mq-num text-right">{i.change_1d?.pct != null ? `${formatNumber(i.change_1d.pct, locale, 2)}%` : "n/a"}</td>
              <td><DataBadge status={i.quote ? "delayed" : i.status_data} testId={`watchlist-status-${i.instrument_id}`} /></td>
              <td className="mq-num">{i.recent_news}</td><td className="mq-num">{i.next_earnings?.date || "—"}</td>
              <td><select value={i.status} onChange={(e) => call(() => api.put(`/watchlists/${wl.id}/items/${i.instrument_id}`, { instrument_id: i.instrument_id, tags: i.tags, note: i.note, status: e.target.value }))} className="bg-mq-input text-xs" data-testid={`watchlist-research-status-${i.instrument_id}`}>
                {["researching", "monitoring", "on_hold", "archived"].map((s) => <option key={s} value={s}>{s}</option>)}</select></td>
              <td><button type="button" className="text-left text-[11px] text-mq-muted hover:text-mq-text" data-testid={`watchlist-edit-${i.instrument_id}`} onClick={() => {
                const tags = window.prompt("Tags (comma separated)", i.tags.join(", ")); if (tags === null) return; const note = window.prompt("Research note", i.note) ?? i.note;
                call(() => api.put(`/watchlists/${wl.id}/items/${i.instrument_id}`, { instrument_id: i.instrument_id, tags: tags.split(",").map((t) => t.trim()).filter(Boolean).slice(0, 10), note, status: i.status })); }}>
                {i.tags.join(", ") || "add tags"}{i.note ? ` · ${i.note.slice(0, 40)}` : ""}</button></td>
              <td><button type="button" className="text-mq-neg" onClick={() => call(() => api.delete(`/watchlists/${wl.id}/items/${i.instrument_id}`))} data-testid={`watchlist-remove-${i.instrument_id}`}>×</button></td>
            </tr>))}</tbody></table>)}
    </section>
  );
}

export default function WatchlistsPage() {
  const { api } = useWorkspace();
  const qc = useQueryClient();
  const { data } = useWatchlists();
  const [name, setName] = useState("");
  const create = async () => { try { await api.post("/watchlists", { name, priority: "normal" }); setName(""); qc.invalidateQueries({ queryKey: ["watchlists"] }); } catch (err) { toast.error(errorMessage(err)); } };
  return (
    <div className="space-y-3" data-testid="watchlists-view">
      <PageHead eyebrow="Research · Watchlists" title="Watchlists" note="Cached prices, news counts and catalysts only. Company news for watchlist equities is collected every 3 hours (high-priority lists first, max 25 symbols per run)."><CollectButton jobs={["company_news"]} label="Collect company news" /></PageHead>
      <div className="flex gap-2"><Input value={name} onChange={(e) => setName(e.target.value)} placeholder="New watchlist name" className="h-8 w-64 bg-mq-input text-xs" data-testid="watchlist-name-input" />
        <Button size="sm" className="h-8 text-xs" disabled={!name.trim()} onClick={create} data-testid="watchlist-create">Create</Button></div>
      {(data?.items || []).map((wl) => <Watchlist key={wl.id} wl={wl} />)}
      {data && !data.items.length && <p className="text-xs text-mq-muted" data-testid="watchlists-empty">No watchlists yet.</p>}
    </div>
  );
}
