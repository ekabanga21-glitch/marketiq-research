import { useEffect, useState } from "react";
import { Navigate, Route, Routes } from "react-router-dom";
import { Sidebar } from "@/app/Sidebar";
import { TopBar } from "@/app/TopBar";
import { MarketHoursStrip } from "@/app/MarketHoursStrip";
import { CommandPalette } from "@/app/CommandPalette";
import { DisclaimerBanner, DemoModeBanner } from "@/app/Banners";
import { NAV_ITEMS } from "@/app/navigation";
import { useWorkspace } from "@/context/WorkspaceContext";
import OverviewPage from "@/features/overview/OverviewPage";
import ScheduledPage from "@/features/scheduled/ScheduledPage";
import DataSourcesPage from "@/features/data-sources/DataSourcesPage";
import ApiUsagePage from "@/features/usage/ApiUsagePage";
import SettingsPage from "@/features/settings/SettingsPage";
import NewsCenterPage from "@/features/news/NewsCenterPage";
import ThemesPage from "@/features/themes/ThemesPage";
import MarketsPage from "@/features/markets/MarketsPage";
import SectorsPage from "@/features/markets/SectorsPage";
import MacroPage from "@/features/markets/MacroPage";
import CalendarPage from "@/features/markets/CalendarPage";
import AssetExplorerPage from "@/features/research/AssetExplorerPage";
import WatchlistsPage from "@/features/research/WatchlistsPage";
import PortfoliosPage from "@/features/research/PortfoliosPage";
import ResearchWorkspacePage from "@/features/notebook/ResearchWorkspacePage";
import BriefingsPage from "@/features/briefings/BriefingsPage";
import AlertsPage from "@/features/briefings/AlertsPage";
import FilingsPage from "@/features/filings/FilingsPage";
import SupplyChainPage from "@/features/supply/SupplyChainPage";

function AssistantRedirect() {
  return <Navigate to="/notebook" replace />;
}

const BUILT = { "/news": NewsCenterPage, "/themes": ThemesPage, "/markets": MarketsPage, "/sectors": SectorsPage, "/macro": MacroPage, "/calendar": CalendarPage, "/assets": AssetExplorerPage, "/watchlists": WatchlistsPage, "/portfolios": PortfoliosPage, "/notebook": ResearchWorkspacePage, "/supply-chains": SupplyChainPage, "/assistant": AssistantRedirect, "/briefings": BriefingsPage, "/alerts": AlertsPage, "/data-sources": DataSourcesPage, "/usage": ApiUsagePage, "/settings": SettingsPage };

export default function AppShell() {
  const { prefs, savePreferences } = useWorkspace();
  const [paletteOpen, setPaletteOpen] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const collapsed = !!prefs?.sidebar_collapsed;

  useEffect(() => {
    const onKey = (e) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") { e.preventDefault(); setPaletteOpen((o) => !o); }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  const toggleSidebar = () => {
    if (window.innerWidth < 768) setMobileOpen((o) => !o);
    else savePreferences({ sidebar_collapsed: !collapsed }, { silent: true });
  };

  return (
    <div className="flex h-screen flex-col bg-mq-bg text-mq-text" data-testid="app-shell">
      <DisclaimerBanner />
      <DemoModeBanner />
      <div className="flex min-h-0 flex-1">
        <Sidebar collapsed={collapsed} mobileOpen={mobileOpen} onNavigate={() => setMobileOpen(false)} />
        <div className="flex min-w-0 flex-1 flex-col">
          <TopBar onToggleSidebar={toggleSidebar} onOpenSearch={() => setPaletteOpen(true)} />
          <MarketHoursStrip />
          <main className="mq-shell-main flex-1 overflow-y-auto px-4 py-5 md:px-6" data-testid="workspace-main">
            <Routes>
              <Route index element={<OverviewPage />} />
              {NAV_ITEMS.filter((i) => i.path !== "/").map((item) => {
                const Page = BUILT[item.path];
                return <Route key={item.key} path={item.path.slice(1)} element={Page ? <Page /> : <ScheduledPage item={item} />} />;
              })}
              <Route path="filings" element={<FilingsPage />} />
              <Route path="*" element={<ScheduledPage notFound />} />
            </Routes>
          </main>
        </div>
      </div>
      <CommandPalette open={paletteOpen} onOpenChange={setPaletteOpen} />
    </div>
  );
}
