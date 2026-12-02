import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { useClerk } from "@clerk/react";
import { Moon, Sun, PanelLeft, Search, LogOut, Settings, UserRound } from "lucide-react";
import { Button } from "@/components/ui/button";
import {
  DropdownMenu, DropdownMenuContent, DropdownMenuItem, DropdownMenuLabel, DropdownMenuSeparator, DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";
import { NotificationsPopover } from "@/app/NotificationsPopover";
import { DataBadge } from "@/components/data/DataBadge";
import { useWorkspace } from "@/context/WorkspaceContext";
import { useTheme } from "@/context/ThemeContext";
import { formatClock, formatTimestamp } from "@/lib/format";

function LastUpdateIndicator() {
  const { status, timeZone } = useWorkspace();
  const last = status?.last_data_update;
  return (
    <Tooltip>
      <TooltipTrigger asChild>
        <div className="hidden items-center gap-2 lg:flex" data-testid="last-data-update-indicator" tabIndex={0}>
          <span className="mq-eyebrow">Last data update</span>
          <span className="mq-num text-xs text-mq-text">{last ? formatTimestamp(last, timeZone) : "No data collected"}</span>
          <DataBadge status={last ? status.data_status : "missing"} testId="last-data-update-badge" />
        </div>
      </TooltipTrigger>
      <TooltipContent className="max-w-xs text-xs">{status?.data_status_note || "Loading status…"}</TooltipContent>
    </Tooltip>
  );
}

function Clock() {
  const { timeZone, locale } = useWorkspace();
  const [now, setNow] = useState(new Date());
  useEffect(() => { const t = setInterval(() => setNow(new Date()), 1000); return () => clearInterval(t); }, []);
  return <span className="mq-num hidden text-xs text-mq-muted xl:inline" data-testid="topbar-clock">{formatClock(now, timeZone, locale)}</span>;
}

function UserMenu() {
  const { me } = useWorkspace();
  const { signOut } = useClerk();
  const navigate = useNavigate();
  return (
    <DropdownMenu>
      <DropdownMenuTrigger asChild>
        <Button variant="ghost" size="icon" className="h-8 w-8 text-mq-muted hover:text-mq-text" data-testid="user-menu-button" aria-label="User menu">
          <UserRound className="h-4 w-4" />
        </Button>
      </DropdownMenuTrigger>
      <DropdownMenuContent align="end" className="w-64">
        <DropdownMenuLabel>
          <p className="truncate text-sm" data-testid="user-menu-email">{me.data?.email}</p>
          <p className="mq-eyebrow mt-0.5">Owner · {me.data?.env}</p>
        </DropdownMenuLabel>
        <DropdownMenuSeparator />
        <DropdownMenuItem data-testid="user-menu-settings" onClick={() => navigate("/settings")}><Settings className="mr-2 h-4 w-4" />Settings</DropdownMenuItem>
        <DropdownMenuItem data-testid="user-menu-sign-out" onClick={() => signOut()}><LogOut className="mr-2 h-4 w-4" />Sign out</DropdownMenuItem>
      </DropdownMenuContent>
    </DropdownMenu>
  );
}

export function ThemeToggle() {
  const { theme, setTheme } = useTheme();
  const { savePreferences } = useWorkspace();
  const next = theme === "dark" ? "light" : "dark";
  return (
    <Button variant="ghost" size="icon" className="h-8 w-8 text-mq-muted hover:text-mq-text" data-testid="theme-toggle-button"
      aria-label={`Switch to ${next} mode`} onClick={() => { setTheme(next); savePreferences({ theme: next }, { silent: true }); }}>
      {theme === "dark" ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
    </Button>
  );
}

export function TopBar({ onToggleSidebar, onOpenSearch }) {
  return (
    <header className="flex h-12 shrink-0 items-center gap-3 border-b border-mq-line bg-mq-sidebar px-3" data-testid="terminal-topbar">
      <Button variant="ghost" size="icon" className="h-8 w-8 text-mq-muted hover:text-mq-text" onClick={onToggleSidebar}
        data-testid="sidebar-toggle-button" aria-label="Toggle sidebar">
        <PanelLeft className="h-4 w-4" />
      </Button>
      <button type="button" onClick={onOpenSearch} data-testid="global-command-search-trigger"
        className="flex h-8 w-full max-w-md items-center gap-2 rounded-[3px] border border-mq-line bg-mq-input px-2.5 text-left text-xs text-mq-muted transition-colors hover:border-mq-accent/60">
        <Search className="h-3.5 w-3.5" aria-hidden="true" />
        <span className="flex-1 truncate">Search modules, settings, providers, actions…</span>
        <kbd className="hidden rounded-[2px] border border-mq-line px-1 font-mono text-[10px] sm:inline">Ctrl K</kbd>
      </button>
      <div className="ml-auto flex items-center gap-3">
        <LastUpdateIndicator />
        <Clock />
        <div className="flex items-center gap-0.5">
          <ThemeToggle />
          <NotificationsPopover />
          <UserMenu />
        </div>
      </div>
    </header>
  );
}
