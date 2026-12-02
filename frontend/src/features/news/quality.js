export const QUALITY = {
  material: { label: "Material", tone: "text-emerald-500 border-emerald-500/40 bg-emerald-500/10" },
  emerging: { label: "Emerging", tone: "text-amber-500 border-amber-500/40 bg-amber-500/10" },
  contextual: { label: "Contextual", tone: "text-blue-500 border-blue-500/40 bg-blue-500/10" },
  noise: { label: "Potential noise", tone: "text-slate-400 border-slate-400/40 bg-slate-400/10" },
  unclassified: { label: "Unclassified", tone: "text-slate-400 border-slate-400/40 bg-slate-400/10" },
};

export const AI_STATUS = {
  analyzed: { label: "AI analysed", tone: "text-mq-accent border-mq-accent/40 bg-mq-accent/10" },
  not_analyzed: { label: "Not analysed", tone: "text-slate-400 border-slate-400/40 bg-slate-400/10" },
  pending: { label: "AI pending", tone: "text-amber-500 border-amber-500/40 bg-amber-500/10" },
  failed: { label: "AI failed", tone: "text-red-500 border-red-500/40 bg-red-500/10" },
  insufficient_evidence: { label: "Insufficient evidence", tone: "text-slate-400 border-slate-400/40 bg-slate-400/10" },
};

export const DIRECTION = { positive: "text-mq-pos", negative: "text-mq-neg", mixed: "text-mq-warn", neutral: "text-mq-muted", uncertain: "text-mq-muted" };

export const RELATION = { original: "First report", independent_report: "Independent report", update: "Update", duplicate: "Exact duplicate" };

export const pretty = (s) => (s ? s.replace(/_/g, " ") : "Unknown");

export function presetRange(preset, custom) {
  const now = new Date();
  const start = (d) => { const x = new Date(d); x.setHours(0, 0, 0, 0); return x; };
  switch (preset) {
    case "today": return { date_from: start(now).toISOString() };
    case "7d": return { date_from: new Date(now - 7 * 864e5).toISOString() };
    case "30d": return { date_from: new Date(now - 30 * 864e5).toISOString() };
    case "ytd": return { date_from: new Date(now.getFullYear(), 0, 1).toISOString() };
    case "custom": return {
      ...(custom.from ? { date_from: new Date(custom.from).toISOString() } : {}),
      ...(custom.to ? { date_to: new Date(`${custom.to}T23:59:59`).toISOString() } : {}),
    };
    default: return {};
  }
}
