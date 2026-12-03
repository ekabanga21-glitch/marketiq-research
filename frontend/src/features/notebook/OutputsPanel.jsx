import { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { Copy, Download, Trash2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { useWorkspace } from "@/context/WorkspaceContext";
import { errorMessage } from "@/lib/api";
import { Pick } from "@/features/notebook/AddToResearch";

function Editor({ doc, onSaved }) {
  const { api } = useWorkspace();
  const [title, setTitle] = useState(doc.title);
  const [secs, setSecs] = useState(doc.sections);
  const save = async () => { try { await api.put(`/research/outputs/${doc.id}`, { title, sections: secs }); toast.success("Document saved"); onSaved(); } catch (err) { toast.error(errorMessage(err)); } };
  const exportMd = async () => {
    try {
      const { data } = await api.get(`/research/outputs/${doc.id}/markdown`, { responseType: "text" });
      const url = URL.createObjectURL(new Blob([data], { type: "text/markdown" }));
      const a = Object.assign(document.createElement("a"), { href: url, download: `${title.replace(/[^\w-]+/g, "_").slice(0, 60)}.md` });
      a.click(); URL.revokeObjectURL(url);
    } catch (err) { toast.error(errorMessage(err)); }
  };
  return (
    <div className="space-y-2" data-testid={`output-editor-${doc.id}`}>
      <div className="flex flex-wrap gap-2">
        <Input value={title} onChange={(e) => setTitle(e.target.value)} className="h-8 flex-1 bg-mq-input text-xs" data-testid="output-title" />
        <Button size="sm" className="h-8 text-xs" onClick={save} data-testid="output-save">Save</Button>
        <Button size="sm" variant="outline" className="h-8 text-xs" onClick={exportMd} data-testid="output-export"><Download className="mr-1 h-3.5 w-3.5" />Markdown</Button>
      </div>
      {secs.map((s, i) => (
        <label key={s.heading + i} className="block space-y-1"><span className="mq-eyebrow">{s.heading}</span>
          <Textarea value={s.body} onChange={(e) => setSecs(secs.map((x, j) => (j === i ? { ...x, body: e.target.value } : x)))} className="min-h-[70px] bg-mq-input text-xs" data-testid={`output-section-${i}`} /></label>))}
      <p className="text-[10px] text-mq-muted">Markdown export appends the evidence register with current source classifications and lists any records suspended for evidence review.</p>
    </div>
  );
}

export function OutputsPanel({ projectId }) {
  const { api } = useWorkspace();
  const qc = useQueryClient();
  const [tpl, setTpl] = useState("company_note");
  const [openId, setOpenId] = useState(null);
  const [busy, setBusy] = useState(false);
  const tpls = useQuery({ queryKey: ["research-templates"], queryFn: async () => (await api.get("/research/templates")).data });
  const docs = useQuery({ queryKey: ["research-outputs", projectId], queryFn: async () => (await api.get(`/research/outputs?project_id=${projectId}`)).data });
  const refresh = () => qc.invalidateQueries({ queryKey: ["research-outputs", projectId] });
  const call = async (fn) => { try { const r = await fn(); refresh(); return r; } catch (err) { toast.error(errorMessage(err)); return null; } };
  const doc = docs.data?.items?.find((d) => d.id === openId);
  return (
    <div className="space-y-3" data-testid="outputs-panel">
      <div className="flex flex-wrap gap-2">
        <div className="w-64"><Pick value={tpl} onChange={setTpl} options={(tpls.data?.items || []).map((t) => [t.id, t.name])} testId="output-template" /></div>
        <Button size="sm" className="h-8 text-xs" disabled={busy} onClick={async () => { setBusy(true); const r = await call(() => api.post(`/research/outputs?template=${tpl}&project_id=${projectId}`)); setBusy(false); if (r) setOpenId(r.data.id); }} data-testid="output-create">New document</Button>
      </div>
      <ul className="space-y-1 text-xs">{(docs.data?.items || []).map((d) => (
        <li key={d.id} className={`flex items-center justify-between border-b border-mq-line/50 py-1 ${d.id === openId ? "text-mq-accent" : ""}`} data-testid={`output-${d.id}`}>
          <button type="button" onClick={() => setOpenId(d.id)} className="text-left hover:text-mq-accent" data-testid={`output-open-${d.id}`}>{d.title}</button>
          <span className="flex gap-2">
            <button type="button" onClick={() => call(() => api.post(`/research/outputs/${d.id}/copy`))} aria-label="Copy" data-testid={`output-copy-${d.id}`}><Copy className="h-3.5 w-3.5" /></button>
            <button type="button" onClick={() => call(() => api.delete(`/research/outputs/${d.id}`))} aria-label="Delete" data-testid={`output-delete-${d.id}`}><Trash2 className="h-3.5 w-3.5" /></button></span></li>))}</ul>
      {doc && <Editor key={doc.id + doc.updated_at} doc={doc} onSaved={refresh} />}
    </div>
  );
}
