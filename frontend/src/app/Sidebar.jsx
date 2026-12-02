import { NavLink } from "react-router-dom";
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";
import { CURRENT_PHASE, NAV_SECTIONS } from "@/app/navigation";

function NavItem({ item, collapsed, onNavigate }) {
  const Icon = item.icon;
  const link = (
    <NavLink
      to={item.path}
      end={item.path === "/"}
      onClick={onNavigate}
      data-testid={`nav-item-${item.key}`}
      className={({ isActive }) =>
        `group flex h-8 items-center gap-2.5 rounded-[3px] px-2 text-[13px] transition-colors duration-150 ${
          isActive ? "bg-mq-accent/15 text-mq-text shadow-[inset_2px_0_0_var(--mq-accent)]" : "text-mq-muted hover:bg-mq-hover hover:text-mq-text"
        } ${collapsed ? "md:justify-center md:px-0" : ""}`
      }
    >
      <Icon className="h-4 w-4 shrink-0" aria-hidden="true" />
      <span className={`flex-1 truncate ${collapsed ? "md:hidden" : ""}`}>{item.label}</span>
      {item.phase > CURRENT_PHASE && (
        <span className={`font-mono text-[9px] text-mq-muted/70 ${collapsed ? "md:hidden" : ""}`} aria-label={`Scheduled for phase ${item.phase}`}>P{item.phase}</span>
      )}
    </NavLink>
  );
  if (!collapsed) return link;
  return (
    <Tooltip>
      <TooltipTrigger asChild>{link}</TooltipTrigger>
      <TooltipContent side="right" className="text-xs">{item.label}{item.phase > CURRENT_PHASE ? ` · Phase ${item.phase}` : ""}</TooltipContent>
    </Tooltip>
  );
}

export function Sidebar({ collapsed, mobileOpen, onNavigate }) {
  return (
    <>
      {mobileOpen && <div className="fixed inset-0 z-30 bg-black/50 md:hidden" onClick={onNavigate} aria-hidden="true" />}
      <aside
        data-testid="terminal-sidebar"
        aria-label="Primary navigation"
        className={`fixed inset-y-0 left-0 z-40 flex w-64 flex-col border-r border-mq-line bg-mq-sidebar transition-[width,transform] duration-200 md:static md:translate-x-0 ${
          mobileOpen ? "translate-x-0" : "-translate-x-full"
        } ${collapsed ? "md:w-16" : "md:w-60"}`}
      >
        <div className={`flex h-12 items-center gap-2 border-b border-mq-line px-4 ${collapsed ? "md:justify-center md:px-0" : ""}`}>
          <div className="flex h-6 w-6 items-center justify-center rounded-[3px] bg-mq-accent font-mono text-[10px] font-semibold text-white">IQ</div>
          <span className={`text-sm font-semibold tracking-tight ${collapsed ? "md:hidden" : ""}`}>MarketIQ</span>
          <span className={`ml-auto font-mono text-[9px] text-mq-muted ${collapsed ? "md:hidden" : ""}`}>v0.2 · P2</span>
        </div>
        <nav className="flex-1 overflow-y-auto px-2 py-3">
          {NAV_SECTIONS.map((section) => (
            <div key={section.label} className="mb-4">
              <p className={`mq-eyebrow mb-1.5 px-2 ${collapsed ? "md:text-center md:px-0" : ""}`} data-testid={`nav-section-${section.label.toLowerCase()}`}>
                {collapsed ? <span className="hidden md:inline">·</span> : null}
                <span className={collapsed ? "md:hidden" : ""}>{section.label}</span>
              </p>
              <div className="space-y-0.5">
                {section.items.map((item) => <NavItem key={item.key} item={item} collapsed={collapsed} onNavigate={onNavigate} />)}
              </div>
            </div>
          ))}
        </nav>
      </aside>
    </>
  );
}
