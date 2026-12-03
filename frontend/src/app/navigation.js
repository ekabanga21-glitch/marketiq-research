import {
  LayoutDashboard, Newspaper, CandlestickChart, PieChart, Landmark, CalendarDays,
  Search, ListChecks, Sparkles, Network, Briefcase, NotebookPen, FileText, Bot, BellRing, Database, Gauge, Settings,
} from "lucide-react";

export const CURRENT_PHASE = 6;

export const NAV_SECTIONS = [
  {
    label: "Intelligence",
    items: [
      { key: "overview", label: "Overview", path: "/", icon: LayoutDashboard, phase: 1 },
      { key: "news-center", label: "News Center", path: "/news", icon: Newspaper, phase: 2,
        scope: ["Aggregated financial news with publisher, author, timestamp and original URL", "Deduplication by normalized URL, content hash and headline similarity", "Event grouping preserving every source link", "Advanced search and filters, saved/read status, archive", "AI event analysis (manual, budget-capped, headline/description evidence only)"] },
      { key: "markets", label: "Markets", path: "/markets", icon: CandlestickChart, phase: 4,
        scope: ["Global equity indices, yields, commodities, FX, volatility", "Source, timestamp, currency and live/delayed/EOD status on every observation", "ETF proxies always labelled PROXY"] },
      { key: "sectors", label: "Sectors", path: "/sectors", icon: PieChart, phase: 4,
        scope: ["All 11 GICS sectors with industries, major companies and representative ETFs", "Performance, news, sensitivities, risks and catalysts", "Sector and industry favourites"] },
      { key: "macroeconomics", label: "Macroeconomics", path: "/macro", icon: Landmark, phase: 4,
        scope: ["CPI, PCE, GDP, payrolls, policy rates, yield curves, spreads, PMI", "Observation vs publication dates, revisions, surprises", "Educational cross-asset implications"] },
      { key: "market-themes", label: "Market Themes", path: "/themes", icon: Sparkles, phase: 3,
        scope: ["Daily, weekly, monthly and annual market themes and narratives", "Global, regional, sector and industry filters", "Emerging, accelerating, established, fading and structural narratives", "Supporting evidence and counterarguments", "Direct and indirect financial implications"] },
      { key: "calendar", label: "Calendar", path: "/calendar", icon: CalendarDays, phase: 4,
        scope: ["Daily, weekly and monthly views", "Economic releases, central bank meetings, earnings, dividends", "Displayed in your selected time zone"] },
    ],
  },
  {
    label: "Research",
    items: [
      { key: "asset-explorer", label: "Asset Explorer", path: "/assets", icon: Search, phase: 5,
        scope: ["Separate searchable stock and ETF universes", "Company and fund profiles, prices, metrics, holdings", "Fixed-income fields where available — never invented"] },
      { key: "watchlists", label: "Watchlists", path: "/watchlists", icon: ListChecks, phase: 5,
        scope: ["Multiple watchlists with categories and research priorities", "Relevant news, catalysts and notes"] },
      { key: "model-portfolios", label: "Model Portfolios", path: "/portfolios", icon: Briefcase, phase: 5,
        scope: ["Hypothetical positions, CSV import/export", "Deterministic weights, allocation and concentration metrics", "Benchmark comparison and news exposure mapping"] },
      { key: "research-notebook", label: "Research Workspace", path: "/notebook", icon: NotebookPen, phase: 6,
        scope: ["Research projects, theses, evidence library and outputs", "Corporate filings reader (from projects and Asset Explorer)", "Facts, assumptions and AI drafts kept separate"] },
      { key: "supply-chains", label: "Supply Chains", path: "/supply-chains", icon: Network, phase: 6,
        scope: ["Upstream suppliers and downstream customers", "Industry and geographic dependencies", "Supply disruptions and their direct/indirect financial implications", "Evidence-supported company relationships only"] },
      { key: "daily-briefings", label: "Daily Briefings", path: "/briefings", icon: FileText, phase: 7,
        scope: ["Morning, midday, closing and weekly briefings", "Observed movements separated from inferred explanations", "Not generated without sufficient data"] },
      { key: "ai-assistant", label: "AI Assistant (in Research Workspace)", path: "/assistant", icon: Bot, phase: 6,
        scope: ["Answers grounded in MarketIQ's stored data with references", "Flags missing, conflicting and outdated information", "Research support only — not financial advice"] },
    ],
  },
  {
    label: "System",
    items: [
      { key: "alerts", label: "Alerts", path: "/alerts", icon: BellRing, phase: 7,
        scope: ["High-impact news, watchlist, earnings, release and threshold alerts", "Importance thresholds, duplicate suppression, quiet hours, history"] },
      { key: "data-sources", label: "Data Sources", path: "/data-sources", icon: Database, phase: 1 },
      { key: "api-usage", label: "API Usage", path: "/usage", icon: Gauge, phase: 1 },
      { key: "settings", label: "Settings", path: "/settings", icon: Settings, phase: 1 },
    ],
  },
];

export const NAV_ITEMS = NAV_SECTIONS.flatMap((s) => s.items);

export const ROADMAP = [
  { phase: 1, title: "Application foundation" },
  { phase: 2, title: "News ingestion, caching, search & event grouping" },
  { phase: 3, title: "AI news intelligence & analysis" },
  { phase: 4, title: "Market & macroeconomic data" },
  { phase: 5, title: "Asset Explorer, watchlists & model portfolios" },
  { phase: 6, title: "Research notebook, filings & AI assistant" },
  { phase: 7, title: "Briefings, alerts & scheduled automation" },
  { phase: 8, title: "Integration, security review, performance & deployment" },
];
