import { Info, FlaskConical } from "lucide-react";
import { useWorkspace } from "@/context/WorkspaceContext";

export function DisclaimerBanner() {
  return (
    <div className="flex h-6 shrink-0 items-center gap-2 border-b border-mq-line bg-mq-sidebar px-3 font-mono text-[10px] uppercase tracking-[0.08em] text-mq-muted" data-testid="terminal-disclaimer-banner" role="note">
      <Info className="h-3 w-3 text-mq-accent" aria-hidden="true" />
      <span className="truncate">Informational research use only · Not investment advice · No brokerage connectivity or trade execution</span>
    </div>
  );
}

export function DemoModeBanner() {
  const { prefs, savePreferences } = useWorkspace();
  if (!prefs?.demo_mode) return null;
  return (
    <div className="flex shrink-0 items-center gap-2 border-b border-fuchsia-500/40 bg-fuchsia-500/10 px-3 py-1 text-xs text-fuchsia-300 dark:text-fuchsia-300" data-testid="terminal-demo-mode-banner" role="status">
      <FlaskConical className="h-3.5 w-3.5" aria-hidden="true" />
      <span className="font-mono text-[10px] font-semibold uppercase tracking-[0.08em]">Demo mode</span>
      <span className="truncate text-mq-text/80">Demonstration data is labelled DEMO and isolated from real data. No demonstration datasets exist in Phase 1.</span>
      <button type="button" className="ml-auto shrink-0 underline-offset-2 hover:underline" onClick={() => savePreferences({ demo_mode: false })} data-testid="demo-mode-turn-off">
        Turn off
      </button>
    </div>
  );
}
