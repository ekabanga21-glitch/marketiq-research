import { useEffect, useRef, useState } from "react";
import { useLocation } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { Check, ChevronsUpDown, Save } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Switch } from "@/components/ui/switch";
import { RadioGroup, RadioGroupItem } from "@/components/ui/radio-group";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover";
import { Command, CommandEmpty, CommandInput, CommandItem, CommandList } from "@/components/ui/command";
import { Skeleton } from "@/components/ui/skeleton";
import { useWorkspace } from "@/context/WorkspaceContext";
import { useTheme } from "@/context/ThemeContext";
import { TIME_ZONES, formatClock } from "@/lib/format";
import { AuditLog } from "@/features/settings/AuditLog";
import { AiEngineStatus } from "@/features/settings/AiEngineStatus";

function Section({ id, title, description, children }) {
  return (
    <section id={id} className="mq-panel scroll-mt-4 p-4" data-testid={`settings-section-${id}`}>
      <h2 className="text-sm font-semibold uppercase tracking-tight">{title}</h2>
      {description && <p className="mt-1 text-xs text-mq-muted">{description}</p>}
      <div className="mt-4 grid gap-4 md:grid-cols-2">{children}</div>
    </section>
  );
}

function Field({ label, hint, children, htmlFor }) {
  return (
    <div className="space-y-1.5">
      <Label htmlFor={htmlFor} className="text-xs font-medium">{label}</Label>
      {children}
      {hint && <p className="text-[11px] text-mq-muted">{hint}</p>}
    </div>
  );
}

function TimeZonePicker({ value, onChange }) {
  const [open, setOpen] = useState(false);
  return (
    <Popover open={open} onOpenChange={setOpen}>
      <PopoverTrigger asChild>
        <Button variant="outline" role="combobox" className="h-9 w-full justify-between bg-mq-input font-mono text-xs" data-testid="settings-timezone-select">
          {value}<ChevronsUpDown className="h-3.5 w-3.5 opacity-60" />
        </Button>
      </PopoverTrigger>
      <PopoverContent className="w-[320px] p-0" align="start">
        <Command>
          <CommandInput placeholder="Search time zones…" data-testid="settings-timezone-search" />
          <CommandList>
            <CommandEmpty>No time zone found.</CommandEmpty>
            {TIME_ZONES.map((tz) => (
              <CommandItem key={tz} value={tz} onSelect={() => { onChange(tz); setOpen(false); }} className="font-mono text-xs" data-testid={`tz-option-${tz}`}>
                <Check className={`mr-2 h-3.5 w-3.5 ${tz === value ? "opacity-100" : "opacity-0"}`} />{tz}
              </CommandItem>
            ))}
          </CommandList>
        </Command>
      </PopoverContent>
    </Popover>
  );
}

const numberField = (form, set, key, props) => (
  <Input id={key} type="number" value={form[key]} onChange={(e) => set(key, e.target.value === "" ? "" : Number(e.target.value))}
    className="mq-num h-9 bg-mq-input text-xs" {...props} />
);

export default function SettingsPage() {
  const { prefs, prefsLoading, prefsError, refetchPrefs, savePreferences, api, me } = useWorkspace();
  const { setTheme } = useTheme();
  const location = useLocation();
  const [form, setForm] = useState(null);
  const [saving, setSaving] = useState(false);
  const [touched, setTouched] = useState(() => new Set());
  const formRef = useRef(form);
  const touchedRef = useRef(touched);
  formRef.current = form;
  touchedRef.current = touched;
  const providers = useQuery({ queryKey: ["providers"], queryFn: async () => (await api.get("/providers")).data });

  useEffect(() => {
    if (prefs) setForm((f) => (f ? { ...prefs, ...Object.fromEntries([...touched].map((k) => [k, f[k]])) } : prefs));
  }, [prefs]); // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => {
    if (form && location.hash) document.getElementById(location.hash.slice(1))?.scrollIntoView({ behavior: "smooth" });
  }, [location.hash, form]);

  if (prefsError && !form) {
    return <div className="mq-panel p-4 text-sm" data-testid="settings-error">Could not load settings. <button className="text-mq-accent underline" onClick={() => refetchPrefs()} data-testid="settings-retry-button">Retry</button></div>;
  }
  if (prefsLoading || !form) return <Skeleton className="h-96" />;
  const set = (key, value) => { setForm((f) => ({ ...f, [key]: value })); setTouched((t) => new Set(t).add(key)); };
  // Only fields edited on this page are sent, so top-bar theme/sidebar/demo changes are never overwritten.
  const changed = Object.fromEntries([...touched].filter((k) => form[k] !== prefs[k]).map((k) => [k, form[k]]));
  const dirty = Object.keys(changed).length > 0;
  const openai = providers.data?.items?.find((p) => p.id === "openai");

  const save = async () => {
    setSaving(true);
    const sent = changed;
    try {
      const saved = await savePreferences(sent);
      // Keep anything edited while the save was in flight.
      const latest = formRef.current;
      const keep = [...touchedRef.current].filter((k) => !(k in sent) || latest[k] !== sent[k]);
      setForm({ ...saved, ...Object.fromEntries(keep.map((k) => [k, latest[k]])) });
      setTouched(new Set(keep));
    } catch {} finally { setSaving(false); }
  };

  return (
    <div className="max-w-5xl space-y-4" data-testid="settings-view">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <p className="mq-eyebrow">System · Settings</p>
          <h1 className="mt-1 text-xl font-semibold tracking-tight sm:text-2xl">Workspace settings</h1>
          <p className="mt-1 text-xs text-mq-muted">Stored server-side for the owner account. Timestamps are stored in UTC and displayed in your time zone.</p>
        </div>
        <Button onClick={save} disabled={!dirty || saving} className="h-8 text-xs" data-testid="settings-save-button"><Save className="mr-1.5 h-3.5 w-3.5" />{saving ? "Saving…" : "Save changes"}</Button>
      </div>

      <Section id="localization" title="Localization" description="Applies to every timestamp, calendar and number in MarketIQ.">
        <Field label="Time zone" hint={`Current time: ${formatClock(new Date(), form.time_zone)}`}><TimeZonePicker value={form.time_zone} onChange={(v) => set("time_zone", v)} /></Field>
        <Field label="Number & date format">
          <Select value={form.number_locale} onValueChange={(v) => set("number_locale", v)}>
            <SelectTrigger className="h-9 bg-mq-input text-xs" data-testid="settings-number-locale-select"><SelectValue /></SelectTrigger>
            <SelectContent>
              <SelectItem value="en-US">United States (1,234.56)</SelectItem>
              <SelectItem value="en-GB">United Kingdom (1,234.56)</SelectItem>
              <SelectItem value="de-DE">Germany (1.234,56)</SelectItem>
              <SelectItem value="fr-FR">France (1 234,56)</SelectItem>
            </SelectContent>
          </Select>
        </Field>
      </Section>

      <Section id="appearance" title="Appearance">
        <Field label="Theme" hint="Applies immediately; also available from the top bar.">
          <Select value={prefs.theme} onValueChange={(v) => { setTheme(v); savePreferences({ theme: v }, { silent: true }); }}>
            <SelectTrigger className="h-9 bg-mq-input text-xs" data-testid="settings-theme-select"><SelectValue /></SelectTrigger>
            <SelectContent><SelectItem value="dark">Dark</SelectItem><SelectItem value="light">Light</SelectItem></SelectContent>
          </Select>
        </Field>
      </Section>

      <Section id="ai" title="AI key mode" description="AI features begin in Phase 3. Keys are never stored in the browser or shown in responses.">
        <RadioGroup value={form.ai_key_mode} onValueChange={(v) => set("ai_key_mode", v)} className="md:col-span-2" data-testid="settings-ai-key-mode">
          <label className="flex items-start gap-3 rounded-[3px] border border-mq-line p-3 hover:bg-mq-hover">
            <RadioGroupItem value="emergent_universal" data-testid="settings-ai-mode-universal" className="mt-0.5" />
            <span><span className="text-sm">Emergent universal key</span><span className="block text-xs text-mq-muted">Billed from your Emergent balance. No OpenAI account needed.</span></span>
          </label>
          <label className="flex items-start gap-3 rounded-[3px] border border-mq-line p-3 hover:bg-mq-hover">
            <RadioGroupItem value="own_openai" data-testid="settings-ai-mode-own" className="mt-0.5" />
            <span><span className="text-sm">My own OpenAI key</span><span className="block text-xs text-mq-muted">Billed by OpenAI. The key is requested in a secure card when AI is enabled — never pasted into chat or this page.</span></span>
          </label>
        </RadioGroup>
        <AiEngineStatus />
        <p className="text-xs md:col-span-2" data-testid="settings-ai-key-status">
          Key status for saved mode: <span className={openai?.key_configured ? "text-mq-pos" : "text-mq-warn"}>{openai ? (openai.key_configured ? "Configured on server" : "Not configured yet (expected before Phase 3)") : "—"}</span>
        </p>
      </Section>

      <Section id="collection" title="Collection & budgets" description="Used by the budget guard: requests are automatically suspended when the monthly budget is reached.">
        <Field label="News collection interval (minutes)" hint="Default 30. Minimum 15, subject to provider limits." htmlFor="news_collection_interval_minutes">
          {numberField(form, set, "news_collection_interval_minutes", { min: 15, max: 1440, "data-testid": "settings-collection-interval-input" })}
        </Field>
        <Field label="Daily AI analysis limit" hint="Maximum AI analyses per UTC day." htmlFor="daily_ai_limit">
          {numberField(form, set, "daily_ai_limit", { min: 0, max: 2000, "data-testid": "settings-daily-limit-input" })}
        </Field>
        <Field label="Monthly budget (USD)" hint="Approved operating budget $15–30; the server rejects values above $30." htmlFor="monthly_budget_usd">
          {numberField(form, set, "monthly_budget_usd", { min: 0, max: 30, step: 1, "data-testid": "settings-monthly-budget-input" })}
        </Field>
        <Field label="Budget warning threshold (%)" htmlFor="budget_warning_pct">
          {numberField(form, set, "budget_warning_pct", { min: 50, max: 100, "data-testid": "settings-budget-warning-input" })}
        </Field>
      </Section>

      <Section id="demo" title="Demonstration mode" description="When on, a persistent banner is shown. Demonstration data is always labelled DEMO and isolated from real data.">
        <div className="flex items-center gap-3">
          <Switch id="demo_mode" checked={prefs.demo_mode} onCheckedChange={(v) => savePreferences({ demo_mode: v })} data-testid="settings-demo-mode-switch" />
          <Label htmlFor="demo_mode" className="text-sm">{prefs.demo_mode ? "On" : "Off"} (applies immediately)</Label>
        </div>
      </Section>

      <section id="account" className="mq-panel p-4" data-testid="settings-section-account">
        <h2 className="text-sm font-semibold uppercase tracking-tight">Account</h2>
        <p className="mt-2 text-xs text-mq-muted">Signed in as <span className="text-mq-text" data-testid="settings-account-email">{me.data?.email}</span> · Owner · {me.data?.env} environment. Public registration is closed.</p>
      </section>

      <AuditLog />
    </div>
  );
}
