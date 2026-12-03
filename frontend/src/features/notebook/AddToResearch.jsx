import { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { BookPlus } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogTrigger } from "@/components/ui/dialog";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Textarea } from "@/components/ui/textarea";
import { useWorkspace } from "@/context/WorkspaceContext";
import { errorMessage } from "@/lib/api";

export const CLASS_LABELS = { primary: "Primary source", secondary: "Secondary source", owner_assumption: "Owner assumption", unverified: "Unverified claim", ai_interpretation: "AI interpretation" };

export function useProjects(params = "") {
  const { api } = useWorkspace();
  return useQuery({ queryKey: ["research-projects", params], queryFn: async () => (await api.get(`/research/projects${params}`)).data });
}

function Pick({ value, onChange, options, testId, placeholder }) {
  return (
    <Select value={value} onValueChange={onChange}>
      <SelectTrigger className="h-8 bg-mq-input text-xs" data-testid={testId}><SelectValue placeholder={placeholder} /></SelectTrigger>
      <SelectContent>{options.map(([v, l]) => <SelectItem key={v} value={v} className="text-xs">{l}</SelectItem>)}</SelectContent>
    </Select>
  );
}

export function AddToResearch({ refType, refId, extra = {}, label = "Add to research", testId = "add-to-research" }) {
  const { api } = useWorkspace();
  const qc = useQueryClient();
  const [open, setOpen] = useState(false);
  const [pid, setPid] = useState("");
  const [stance, setStance] = useState("context");
  const [cls, setCls] = useState("default");
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState(false);
  const { data } = useProjects();
  const save = async () => {
    setBusy(true);
    try {
      await api.post(`/research/projects/${pid}/evidence`, { ref_type: refType, ref_id: refId, stance, owner_note: note, ...(cls !== "default" ? { classification: cls } : {}), ...extra });
      toast.success("Added to research project with source provenance");
      qc.invalidateQueries({ queryKey: ["research-project", pid] });
      setOpen(false); setNote("");
    } catch (err) { toast.error(errorMessage(err)); } finally { setBusy(false); }
  };
  return (
    <Dialog open={open} onOpenChange={setOpen}>
      <DialogTrigger asChild>
        <button type="button" className="inline-flex items-center gap-1 text-[11px] text-mq-muted hover:text-mq-accent" data-testid={testId}><BookPlus className="h-3.5 w-3.5" />{label}</button>
      </DialogTrigger>
      <DialogContent className="max-w-md" data-testid={`${testId}-dialog`}>
        <DialogHeader><DialogTitle className="text-sm">Add to a research project</DialogTitle></DialogHeader>
        <div className="space-y-2 text-xs">
          {!data?.items?.length ? <p className="text-mq-muted">No open projects — create one in the Research Workspace first.</p> : (
            <Pick value={pid} onChange={setPid} options={data.items.map((p) => [p.id, p.title])} testId={`${testId}-project`} placeholder="Choose project" />)}
          <Pick value={stance} onChange={setStance} options={[["supports", "Supports the thesis"], ["contradicts", "Contradicts the thesis"], ["context", "Context"]]} testId={`${testId}-stance`} />
          <Pick value={cls} onChange={setCls} options={[["default", "Default classification for this source"], ...Object.entries(CLASS_LABELS).filter(([k]) => k !== "ai_interpretation")]} testId={`${testId}-class`} />
          <Textarea value={note} onChange={(e) => setNote(e.target.value)} placeholder="Your observation (optional)" className="min-h-[60px] bg-mq-input text-xs" data-testid={`${testId}-note`} />
          <p className="text-[10px] text-mq-muted">Title, publisher, date and URL are taken from the stored record, not typed in. Market, macro and statement values are saved as a dated snapshot.</p>
          <Button size="sm" className="h-8 w-full text-xs" disabled={!pid || busy} onClick={save} data-testid={`${testId}-save`}>Add evidence</Button>
        </div>
      </DialogContent>
    </Dialog>
  );
}

export { Pick };
