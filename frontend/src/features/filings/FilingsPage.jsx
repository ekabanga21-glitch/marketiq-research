import { useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { useWorkspace } from "@/context/WorkspaceContext";
import { errorMessage } from "@/lib/api";
import { formatTimestamp } from "@/lib/format";
import { PageHead } from "@/features/markets/MarketsPage";
import { AddToResearch } from "@/features/notebook/AddToResearch";

export function InstrumentPicker({ onPick, testId = "instrument-picker" }) {
  const { api } = useWorkspace();
  const [q, setQ] = useState("");
  const { data } = useQuery({ queryKey: ["asset-search", q], enabled: q.length > 1, queryFn: async () => (await api.get(`/assets/search?q=${encodeURIComponent(q)}&limit=8`)).data });
  return (
    <div className="relative w-72">
      <Input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search company or ticker" className="h-8 bg-mq-input text-xs" data-testid={testId} />
      {q.length > 1 && data?.items?.length > 0 && (
        <ul className="absolute z-20 mt-1 w-full rounded border border-mq-line bg-mq-panel text-xs shadow">{data.items.map((i) => (
          <li key={i.id}><button type="button" onClick={() => { onPick(i); setQ(""); }} className="w-full px-2 py-1 text-left hover:bg-mq-hover" data-testid={`${testId}-opt-${i.id}`}>{i.symbol || i.ticker} · {i.name}</button></li>))}</ul>)}
    </div>
  );
}

function Reader({ docKey }) {
  const { api, timeZone, locale } = useWorkspace();
  const [offset, setOffset] = useState(0);
  const [q, setQ] = useState("");
  const [hits, setHits] = useState(null);
  const { data, isLoading } = useQuery({ queryKey: ["filing-doc", docKey, offset], queryFn: async () => (await api.get(`/filings/doc/${encodeURIComponent(docKey)}?offset=${offset}`)).data });
  const search = async () => { try { setHits((await api.get(`/filings/doc/${encodeURIComponent(docKey)}/search?q=${encodeURIComponent(q)}`)).data); } catch (err) { toast.error(errorMessage(err)); } };
  const [selExtra, setSelExtra] = useState(null);
  useEffect(() => setSelExtra(null), [offset, docKey]);
  const onSelect = () => {
    const s = window.getSelection()?.toString() || "";
    const at = s.length >= 20 ? data.text.indexOf(s) : -1;
    const sel = s.slice(0, 3000);
    setSelExtra(at >= 0 ? { offset: data.offset + at, length: sel.length, expected_text: sel, doc_version: data.version } : null);
  };
  if (isLoading || !data) return <p className="text-xs text-mq-muted">Loading document…</p>;
  return (
    <div className="grid gap-3 lg:grid-cols-4" data-testid="filing-reader">
      <aside className="space-y-2 text-xs">
        <p className="mq-eyebrow">{data.company} · {data.form} · filed {data.filed}</p>
        <a href={data.url} target="_blank" rel="noopener noreferrer nofollow" className="text-mq-accent" data-testid="filing-original">Original SEC document</a>
        <p className="text-[10px] text-mq-muted">Retrieved {formatTimestamp(data.retrieved_at, timeZone, locale)} · {data.chars.toLocaleString()} characters{data.truncated ? " (truncated at parsing limit)" : ""} · shown as plain text</p>
        <p className="mq-eyebrow">Sections</p>
        {data.sections.length ? <ul>{data.sections.map((s) => <li key={s.offset}><button type="button" onClick={() => setOffset(s.offset)} className="text-left hover:text-mq-accent" data-testid={`filing-section-${s.item.replace(" ", "-")}`}>{s.item} {s.title}</button></li>)}</ul>
          : <p className="text-mq-muted">No sections reliably identified — use search or the original document.</p>}
        <p className="text-[10px] text-mq-muted">{data.section_method}</p>
        <div className="flex gap-1"><Input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search document" className="h-8 bg-mq-input text-xs" data-testid="filing-search" />
          <Button size="sm" className="h-8 text-xs" onClick={search} disabled={q.length < 2} data-testid="filing-search-btn">Find</Button></div>
        {hits && <ul className="max-h-80 space-y-1 overflow-y-auto" data-testid="filing-hits">{hits.hits.length ? hits.hits.map((h) => (
          <li key={h.offset} className="border-b border-mq-line/50 pb-1"><button type="button" onClick={() => setOffset(Math.max(0, h.offset - 500))} className="text-left text-[11px] text-mq-muted hover:text-mq-text">…{h.excerpt}…</button>
            <AddToResearch refType="filing_excerpt" refId={docKey} extra={{ offset: Math.max(0, h.offset - 200), length: h.excerpt.length, expected_text: h.excerpt, doc_version: data.version }} label="Add excerpt" testId={`hit-add-${h.offset}`} /></li>)) : <li className="text-mq-muted">No matches.</li>}</ul>}
      </aside>
      <div className="lg:col-span-3">
        <div className="mb-2 flex flex-wrap items-center gap-2 text-xs">
          <Button size="sm" variant="outline" className="h-7 text-xs" disabled={offset === 0} onClick={() => setOffset(Math.max(0, offset - 20000))} data-testid="filing-prev">Previous</Button>
          <span className="mq-num text-mq-muted">{offset.toLocaleString()}–{Math.min(offset + 20000, data.chars).toLocaleString()}</span>
          <Button size="sm" variant="outline" className="h-7 text-xs" disabled={offset + 20000 >= data.chars} onClick={() => setOffset(offset + 20000)} data-testid="filing-next">Next</Button>
          {selExtra ? <AddToResearch refType="filing_excerpt" refId={docKey} extra={selExtra} label="Add selected text to research" testId="filing-add-selection" /> : <span className="text-[10px] text-mq-muted">Select text (20+ characters) to add it as an excerpt.</span>}
        </div>
        <pre onMouseUp={onSelect} className="max-h-[70vh] overflow-y-auto whitespace-pre-wrap rounded border border-mq-line bg-mq-input p-3 font-sans text-xs leading-relaxed" data-testid="filing-text">{data.text}</pre>
      </div>
    </div>
  );
}

export default function FilingsPage() {
  const { api, timeZone, locale } = useWorkspace();
  const qc = useQueryClient();
  const [params, setParams] = useSearchParams();
  const id = params.get("id");
  const doc = params.get("doc");
  const [busy, setBusy] = useState("");
  const { data } = useQuery({ queryKey: ["filings", id], enabled: !!id, queryFn: async () => (await api.get(`/filings?instrument_id=${encodeURIComponent(id)}`)).data });
  const act = async (key, fn) => { setBusy(key); try { const r = await fn(); qc.invalidateQueries({ queryKey: ["filings", id] }); return r; } catch (err) { toast.error(errorMessage(err)); return null; } finally { setBusy(""); } };
  const open = async (f) => { const r = await act(f.accession, () => api.post(`/filings/${f.accession}/retrieve`)); if (r) setParams({ id, doc: r.data.id }); };
  return (
    <div className="space-y-3" data-testid="filings-page">
      <PageHead eyebrow="Research" title="Corporate Filings" note="SEC EDGAR filings, retrieved only when you ask. Documents are shown as sanitized plain text; originals are linked.">
        <InstrumentPicker onPick={(i) => setParams({ id: i.id })} testId="filings-instrument" />
      </PageHead>
      {!id ? <p className="mq-panel p-4 text-xs text-mq-muted">Choose a US-listed company to see its SEC filings.</p> : doc ? (
        <section className="mq-panel p-3"><button type="button" onClick={() => setParams({ id })} className="mb-2 text-[11px] text-mq-muted hover:text-mq-text" data-testid="filing-back">← Filing list</button><Reader docKey={doc} /></section>
      ) : (
        <section className="mq-panel space-y-2 p-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <p className="font-mono text-xs">{id}</p>
            <Button size="sm" className="h-8 text-xs" disabled={busy === "discover" || data?.cik_mapped === false} onClick={() => act("discover", () => api.post(`/filings/discover/${id}`))} data-testid="filings-discover">{busy === "discover" ? "Checking SEC…" : "Check SEC for filings"}</Button>
          </div>
          {data?.cik_mapped === false && <p className="text-xs text-mq-warn">No SEC CIK mapping — filings unavailable for this instrument.</p>}
          {!data?.items?.length ? <p className="text-xs text-mq-muted" data-testid="filings-empty">No filings discovered yet. "Check SEC" makes one request to SEC EDGAR.</p> : (
            <table className="w-full text-xs" data-testid="filings-table"><thead className="text-left text-[10px] uppercase text-mq-muted"><tr><th>Form</th><th>Filed</th><th>Period</th><th>Accession</th><th>Status</th><th /></tr></thead>
              <tbody>{data.items.map((f) => (
                <tr key={f.accession} className="border-t border-mq-line/60" data-testid={`filing-row-${f.accession}`}>
                  <td className="py-1">{f.form}{f.is_amendment && <span className="ml-1 rounded bg-mq-warn/20 px-1 text-[10px] text-mq-warn">Amendment</span>}</td>
                  <td className="mq-num">{f.filed}</td><td className="mq-num">{f.report_date || "—"}</td><td className="font-mono text-[10px]">{f.accession}</td>
                  <td className="text-[10px]">{f.retrieved.length ? `Retrieved ${formatTimestamp(f.retrieved[0].retrieved_at, timeZone, locale)}` : "Not retrieved"}</td>
                  <td className="space-x-2 text-right"><a href={f.url} target="_blank" rel="noopener noreferrer nofollow" className="text-mq-accent">SEC</a>
                    <button type="button" onClick={() => open(f)} disabled={!!busy} className="text-mq-accent" data-testid={`filing-open-${f.accession}`}>{busy === f.accession ? "Retrieving…" : f.retrieved.length ? "Read" : "Retrieve & read"}</button>
                    <AddToResearch refType="filing" refId={f.accession} label="Research" testId={`filing-add-${f.accession}`} /></td>
                </tr>))}</tbody></table>)}
          <p className="text-[10px] text-mq-muted">Original filings and amendments are separate records; an amendment never replaces the original.</p>
        </section>)}
    </div>
  );
}
