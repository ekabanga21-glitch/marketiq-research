import { Radio, Clock, CalendarCheck, History, AlertTriangle, CircleSlash, FlaskConical, Shuffle } from "lucide-react";

export const DATA_STATUSES = {
  live: { label: "Live", icon: Radio, tone: "text-emerald-500 border-emerald-500/40 bg-emerald-500/10",
    description: "Real-time observation delivered by the provider as it occurs, subject to exchange licensing." },
  delayed: { label: "Delayed", icon: Clock, tone: "text-amber-500 border-amber-500/40 bg-amber-500/10",
    description: "Intentionally delayed by the provider or exchange (typically 15–20 minutes). The delay is shown with the value." },
  eod: { label: "End-of-day", icon: CalendarCheck, tone: "text-blue-500 border-blue-500/40 bg-blue-500/10",
    description: "Official closing value for a completed session, updated once per trading day." },
  historical: { label: "Historical", icon: History, tone: "text-indigo-400 border-indigo-400/40 bg-indigo-400/10",
    description: "Past observation from an archive or time series. Not a current quote." },
  stale: { label: "Stale", icon: AlertTriangle, tone: "text-rose-500 border-rose-500/40 bg-rose-500/10",
    description: "Older than the expected refresh interval for its type. Do not treat it as current." },
  missing: { label: "Missing", icon: CircleSlash, tone: "text-slate-400 border-slate-400/40 bg-slate-400/10",
    description: "No observation available — provider disabled, key absent, not covered or request failed. Never silently filled with substitutes." },
  demo: { label: "Demo", icon: FlaskConical, tone: "text-fuchsia-400 border-fuchsia-400/40 bg-fuchsia-400/10",
    description: "Demonstration data, visibly labelled and isolated from real data. Never mixed into real calculations." },
  proxy: { label: "Proxy", icon: Shuffle, tone: "text-cyan-500 border-cyan-500/40 bg-cyan-500/10",
    description: "An instrument used to represent another (e.g. SPY for the S&P 500, GLD for gold). Shown as \"Proxy for X via Y\"; results can differ through fees, tracking error, trading hours and currency." },
};

export const PROVIDER_STATUSES = {
  disabled: { label: "Disabled", tone: "text-slate-400 border-slate-400/40 bg-slate-400/10" },
  awaiting_key: { label: "Awaiting key", tone: "text-amber-500 border-amber-500/40 bg-amber-500/10" },
  awaiting_phase: { label: "Awaiting phase", tone: "text-blue-500 border-blue-500/40 bg-blue-500/10" },
  ready: { label: "Ready", tone: "text-emerald-500 border-emerald-500/40 bg-emerald-500/10" },
};
