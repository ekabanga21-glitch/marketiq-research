import { useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { Copy, Download } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { useWorkspace } from "@/context/WorkspaceContext";
import { errorMessage } from "@/lib/api";
import { formatTimestamp } from "@/lib/format";
import { PageHead } from "@/features/markets/MarketsPage";
import { Pick } from "@/features/notebook/AddToResearch";

const KINDS = [["all", "All types"], ["daily", "Daily"], ["weekly", "Weekly"]];

function SourceLink({ src }) {
  if (src.url) return <a href={src.url} target="_blank" rel="noreferrer" className="text-mq-accent hover:underline">source</a>;
  return src.link ? <Link to={src.link} className="text-mq-accent hover:underline">open</Link> : null;
}

function BriefingDetail({ id }) {
  const { api, timeZone, locale } = useWorkspace();
  const { data: b } = useQuery({ queryKey: ["briefing", id], queryFn: async () => (await api.get(`/briefings/${id}`)).data });
  const md = async () => (await api.get(`/briefings/${id}/markdown`, { responseType: "text" })).data;
  const copy = async () => { try { await navigator.clipboard.writeText(await md()); toast.success("Copied as Markdown"); } catch (err) { toast.error(errorMessage(err)); } };
  const download = async () => {
    const url = URL.createObjectURL(new Blob([await md()], { type: "text/markdown" }));
    Object.assign(document.createElement("a"), { href: url, download: `marketiq-${b.kind}-briefing-${b.for_date}.md` }).click();
    URL.revokeObjectURL(url);
  };
  if (!b) return <p className="text-xs text-mq-muted">Loading…</p>;
  return (
    <article className="mq-panel space-y-4 p-4" data-testid="briefing-detail">
      <header className="flex flex-wrap items-start justify-between gap-2">
        <div>
          <h2 className="text-base font-semibold">{b.kind === "daily" ? "Daily market briefing" : "Weekly market intelligence briefing"} — {b.for_date}</h2>
          <p className="mq-num mt-1 text-[11px] text-mq-muted" data-testid="briefing-meta">
            Generated {formatTimestamp(b.generated_at, timeZone, locale)} ({b.trigger}) · covers {formatTimestamp(b.period_start, timeZone, locale)} → {formatTimestamp(b.period_end, timeZone, locale)}
          </p>
          <p className="mt-1 text-[11px] text-mq-muted">Dated snapshot of stored data — observed facts only, no causal explanations. Not financial advice.</p>
        </div>
        <div className="flex gap-2">
          <Button size="sm" variant="outline" className="h-7 text-xs" onClick={copy} data-testid="briefing-copy-btn"><Copy className="mr-1 h-3 w-3" />Copy</Button>
          <Button size="sm" variant="outline" className="h-7 text-xs" onClick={download} data-testid="briefing-markdown-btn"><Download className="mr-1 h-3 w-3" />Markdown</Button>
        </div>
      </header>
      {b.sections.map((s) => (
        <section key={s.key} data-testid={`briefing-section-${s.key}`}>
          <h3 className="mq-eyebrow mb-1">{s.title}</h3>
          {s.note && <p className="mb-1 text-[11px] text-mq-muted">{s.note}</p>}
          {s.items.length ? (
            <ul className="space-y-1">
              {s.items.map((i, n) => (
                <li key={n} className="text-xs">
                  <span className="text-mq-text">{i.text}</span>
                  <span className="mq-num ml-1 text-[10px] text-mq-muted">observed {i.observed}{i.classification ? ` · ${i.classification}` : ""}{i.proxy ? " · PROXY" : ""}</span>{" "}
                  <SourceLink src={i.source} />
                </li>
              ))}
            </ul>
          ) : <p className="text-xs text-mq-muted">{s.empty}</p>}
        </section>
      ))}
      <section className="border-t border-mq-line pt-2" data-testid="briefing-limitations">
        <h3 className="mq-eyebrow mb-1">Data limitations and stale/unavailable data</h3>
        <ul className="list-disc space-y-0.5 pl-4 text-[11px] text-mq-muted">{b.limitations.map((l, n) => <li key={n}>{l}</li>)}</ul>
      </section>
    </article>
  );
}

export default function BriefingsPage() {
  const { api, timeZone, locale } = useWorkspace();
  const qc = useQueryClient();
  const [params, setParams] = useSearchParams();
  const [kind, setKind] = useState("all");
  const [from, setFrom] = useState("");
  const [to, setTo] = useState("");
  const [busy, setBusy] = useState(false);
  const sel = params.get("id");
  const q = { ...(kind !== "all" && { kind }), ...(from && { date_from: from }), ...(to && { date_to: to }) };
  const { data } = useQuery({ queryKey: ["briefings", q], queryFn: async () => (await api.get("/briefings", { params: q })).data });
  const gen = async (k) => {
    setBusy(true);
    try { const { data: r } = await api.post("/briefings/generate", { kind: k }); qc.invalidateQueries({ queryKey: ["briefings"] }); setParams({ id: r.id }); toast.success("Briefing generated from stored data"); }
    catch (err) { toast.error(errorMessage(err)); } finally { setBusy(false); }
  };
  return (
    <div className="space-y-4" data-testid="briefings-page">
      <PageHead eyebrow="Intelligence" title="Briefings" note="Rule-based daily and weekly briefings aggregated from stored MarketIQ data. No provider or AI requests are made. Portfolio performance is omitted.">
        <Button size="sm" className="h-8 text-xs" disabled={busy} onClick={() => gen("daily")} data-testid="generate-daily-btn">Generate daily</Button>
        <Button size="sm" variant="outline" className="h-8 text-xs" disabled={busy} onClick={() => gen("weekly")} data-testid="generate-weekly-btn">Generate weekly</Button>
      </PageHead>
      <div className="grid gap-4 lg:grid-cols-[300px_1fr]">
        <aside className="space-y-2">
          <div className="flex flex-wrap gap-2">
            <div className="w-32"><Pick value={kind} onChange={setKind} options={KINDS} testId="briefing-kind-filter" /></div>
            <Input type="date" value={from} onChange={(e) => setFrom(e.target.value)} className="h-8 w-[132px] bg-mq-input text-xs" data-testid="briefing-date-from" />
            <Input type="date" value={to} onChange={(e) => setTo(e.target.value)} className="h-8 w-[132px] bg-mq-input text-xs" data-testid="briefing-date-to" />
          </div>
          <ul className="space-y-1" data-testid="briefing-history">
            {!data?.items?.length && <li className="text-xs text-mq-muted" data-testid="briefing-history-empty">No saved briefings match.</li>}
            {data?.items?.map((b) => (
              <li key={b.id}>
                <button type="button" onClick={() => setParams({ id: b.id })} data-testid={`briefing-item-${b.id}`}
                  className={`mq-panel w-full p-2 text-left text-xs transition-colors hover:bg-mq-hover ${sel === b.id ? "ring-1 ring-mq-accent" : ""}`}>
                  <span className="font-semibold capitalize">{b.kind}</span> · {b.for_date} <span className="text-mq-muted">({b.trigger})</span>
                  <span className="mq-num block text-[10px] text-mq-muted">{formatTimestamp(b.generated_at, timeZone, locale)}</span>
                </button>
              </li>
            ))}
          </ul>
        </aside>
        {sel ? <BriefingDetail id={sel} /> : <p className="text-xs text-mq-muted">Select or generate a briefing.</p>}
      </div>
    </div>
  );
}
