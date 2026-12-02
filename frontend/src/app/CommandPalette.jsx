import { useNavigate } from "react-router-dom";
import { useClerk } from "@clerk/react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { Database, LayoutGrid, LogOut, Moon, FlaskConical, Settings as SettingsIcon } from "lucide-react";
import {
  CommandDialog, CommandEmpty, CommandGroup, CommandInput, CommandItem, CommandList, CommandSeparator,
} from "@/components/ui/command";
import { CURRENT_PHASE, NAV_SECTIONS } from "@/app/navigation";
import { useWorkspace } from "@/context/WorkspaceContext";
import { useTheme } from "@/context/ThemeContext";

const SETTINGS_SECTIONS = [
  { id: "localization", label: "Time zone & number format" },
  { id: "appearance", label: "Theme" },
  { id: "ai", label: "AI key mode" },
  { id: "collection", label: "Collection interval & budgets" },
  { id: "demo", label: "Demonstration mode" },
  { id: "audit", label: "Security & audit log" },
];

export function CommandPalette({ open, onOpenChange }) {
  const navigate = useNavigate();
  const qc = useQueryClient();
  const { signOut } = useClerk();
  const { api, prefs, savePreferences } = useWorkspace();
  const { theme, setTheme } = useTheme();
  const providers = useQuery({ queryKey: ["providers"], queryFn: async () => (await api.get("/providers")).data, enabled: open });

  const run = (fn) => { onOpenChange(false); fn(); };
  const go = (path) => run(() => navigate(path));

  const resetLayout = async () => {
    await api.delete("/dashboard/layout");
    qc.invalidateQueries({ queryKey: ["layout"] });
    navigate("/");
    toast.success("Overview layout restored to default");
  };

  return (
    <CommandDialog open={open} onOpenChange={onOpenChange}>
      <CommandInput placeholder="Search modules, settings, providers, actions…" data-testid="command-palette-input" />
      <CommandList data-testid="command-palette-list">
        <CommandEmpty>No results.</CommandEmpty>
        {NAV_SECTIONS.map((section) => (
          <CommandGroup key={section.label} heading={section.label}>
            {section.items.map((item) => (
              <CommandItem key={item.key} value={`${section.label} ${item.label}`} onSelect={() => go(item.path)} data-testid={`command-nav-${item.key}`}>
                <item.icon className="mr-2 h-4 w-4" />
                <span>{item.label}</span>
                {item.phase > CURRENT_PHASE && <span className="ml-auto font-mono text-[10px] text-mq-muted">Phase {item.phase}</span>}
              </CommandItem>
            ))}
          </CommandGroup>
        ))}
        <CommandSeparator />
        <CommandGroup heading="Settings">
          {SETTINGS_SECTIONS.map((s) => (
            <CommandItem key={s.id} value={`settings ${s.label}`} onSelect={() => go(`/settings#${s.id}`)} data-testid={`command-settings-${s.id}`}>
              <SettingsIcon className="mr-2 h-4 w-4" />{s.label}
            </CommandItem>
          ))}
        </CommandGroup>
        <CommandGroup heading="Data providers">
          {(providers.data?.items || []).map((p) => (
            <CommandItem key={p.id} value={`provider ${p.name} ${p.category}`} onSelect={() => go(`/data-sources#${p.id}`)} data-testid={`command-provider-${p.id}`}>
              <Database className="mr-2 h-4 w-4" />{p.name}
              <span className="ml-auto font-mono text-[10px] text-mq-muted">{p.enabled ? "Enabled" : "Disabled"}</span>
            </CommandItem>
          ))}
        </CommandGroup>
        <CommandGroup heading="Actions">
          <CommandItem value="action toggle theme dark light" data-testid="command-action-theme"
            onSelect={() => run(() => { const n = theme === "dark" ? "light" : "dark"; setTheme(n); savePreferences({ theme: n }, { silent: true }); })}>
            <Moon className="mr-2 h-4 w-4" />Toggle theme (dark/light)
          </CommandItem>
          <CommandItem value="action toggle demo mode" data-testid="command-action-demo" onSelect={() => run(() => savePreferences({ demo_mode: !prefs?.demo_mode }))}>
            <FlaskConical className="mr-2 h-4 w-4" />{prefs?.demo_mode ? "Turn off" : "Turn on"} demonstration mode
          </CommandItem>
          <CommandItem value="action reset overview layout" data-testid="command-action-reset-layout" onSelect={() => run(resetLayout)}>
            <LayoutGrid className="mr-2 h-4 w-4" />Reset overview layout
          </CommandItem>
          <CommandItem value="action sign out" data-testid="command-action-sign-out" onSelect={() => run(() => signOut())}>
            <LogOut className="mr-2 h-4 w-4" />Sign out
          </CommandItem>
        </CommandGroup>
      </CommandList>
    </CommandDialog>
  );
}
