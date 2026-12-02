"""Curated Phase 4 benchmark universe and macro indicator catalog (stable ids; ticker symbols are provider codes only)."""

# kind: index | etf | yield | spread | fx | commodity | crypto | volatility
# history/quote: (provider_id, provider_code)
def _i(id, name, group, kind, unit, currency=None, country=None, history=None, quote=None, proxy_for=None, exchange=None,
       symbol=None, base=None, quote_ccy=None, note=None, adjustment=None, sector=None, priority=5):
    return {"id": id, "name": name, "group": group, "kind": kind, "unit": unit, "currency": currency, "country": country,
            "history": history, "quote": quote, "proxy_for": proxy_for, "exchange": exchange, "symbol": symbol or id.split(":")[-1].upper(),
            "base_currency": base, "quote_currency": quote_ccy, "note": note, "adjustment": adjustment, "sector": sector, "priority": priority}


IDX_NOTE = "Price index level (excludes dividends)."
ETF_ADJ = "EODHD unadjusted close; returns shown are price returns of the ETF proxy (dividends excluded). Adjusted close is stored but not used, to avoid mixing adjustment vintages."

INSTRUMENTS = [
    # US equity indices (FRED end-of-day)
    _i("idx:spx", "S&P 500", "equities", "index", "index points", "USD", "United States", ("fred", "SP500"), exchange="INDEX", symbol="SPX", note=IDX_NOTE, priority=1),
    _i("idx:ndx", "Nasdaq 100", "equities", "index", "index points", "USD", "United States", ("fred", "NASDAQ100"), exchange="INDEX", symbol="NDX", note=IDX_NOTE, priority=1),
    _i("idx:dji", "Dow Jones Industrial Average", "equities", "index", "index points", "USD", "United States", ("fred", "DJIA"), exchange="INDEX", symbol="DJI", note=IDX_NOTE, priority=1),
    _i("idx:rut", "Russell 2000", "equities", "index", "index points", "USD", "United States", ("eodhd", "RUT.INDX"), exchange="INDEX", symbol="RUT", note=IDX_NOTE, priority=2),
    # Europe / Asia / other (EODHD end-of-day, quota-rotated)
    _i("idx:sxxp", "STOXX Europe 600", "equities", "index", "index points", "EUR", "Europe", ("eodhd", "STOXX.INDX"), exchange="INDEX", symbol="SXXP", note=IDX_NOTE, priority=2),
    _i("idx:ukx", "FTSE 100", "equities", "index", "index points", "GBP", "United Kingdom", ("eodhd", "FTSE.INDX"), exchange="INDEX", symbol="UKX", note=IDX_NOTE, priority=2),
    _i("idx:dax", "DAX", "equities", "index", "index points", "EUR", "Germany", ("eodhd", "GDAXI.INDX"), exchange="INDEX", symbol="DAX",
       note="DAX is a total-return (performance) index — dividends are reinvested by the index methodology.", priority=2),
    _i("idx:cac", "CAC 40", "equities", "index", "index points", "EUR", "France", ("eodhd", "FCHI.INDX"), exchange="INDEX", symbol="CAC", note=IDX_NOTE, priority=2),
    _i("idx:n225", "Nikkei 225", "equities", "index", "index points", "JPY", "Japan", ("eodhd", "N225.INDX"), exchange="INDEX", symbol="N225", note=IDX_NOTE, priority=2),
    _i("idx:hsi", "Hang Seng", "equities", "index", "index points", "HKD", "Hong Kong", ("eodhd", "HSI.INDX"), exchange="INDEX", symbol="HSI", note=IDX_NOTE, priority=2),
    _i("idx:ssec", "Shanghai Composite", "equities", "index", "index points", "CNY", "China", ("eodhd", "000001.SHG"), exchange="SHG", symbol="000001", note=IDX_NOTE, priority=2),
    _i("idx:kospi", "KOSPI", "equities", "index", "index points", "KRW", "South Korea", ("eodhd", "KS11.INDX"), exchange="INDEX", symbol="KS11", note=IDX_NOTE, priority=3),
    _i("idx:tsx", "S&P/TSX Composite", "equities", "index", "index points", "CAD", "Canada", ("eodhd", "GSPTSE.INDX"), exchange="INDEX", symbol="GSPTSE", note=IDX_NOTE, priority=3),
    _i("idx:asx200", "S&P/ASX 200", "equities", "index", "index points", "AUD", "Australia", ("eodhd", "AXJO.INDX"), exchange="INDEX", symbol="AXJO", note=IDX_NOTE, priority=3),
    _i("idx:nifty", "Nifty 50", "equities", "index", "index points", "INR", "India", ("eodhd", "NSEI.INDX"), exchange="INDEX", symbol="NSEI", note=IDX_NOTE, priority=3),
    _i("idx:ibov", "Ibovespa", "equities", "index", "index points", "BRL", "Brazil", ("eodhd", "BVSP.INDX"), exchange="INDEX", symbol="BVSP",
       note="Ibovespa is a total-return index (dividends reinvested).", priority=3),
    # Global benchmark proxies (US-listed ETFs)
    _i("etf:acwi.us", "iShares MSCI ACWI ETF", "equities", "etf", "USD per share", "USD", "Global", ("alpha_vantage", "ACWI"), ("finnhub", "ACWI"),
       proxy_for="MSCI ACWI (global equities)", exchange="US", adjustment="Alpha Vantage daily close, unadjusted (price return).", priority=3),
    _i("etf:efa.us", "iShares MSCI EAFE ETF", "equities", "etf", "USD per share", "USD", "Developed ex-US", ("alpha_vantage", "EFA"), ("finnhub", "EFA"),
       proxy_for="MSCI EAFE (developed markets ex-US/Canada)", exchange="US", adjustment="Alpha Vantage daily close, unadjusted (price return).", priority=3),
    _i("etf:eem.us", "iShares MSCI Emerging Markets ETF", "equities", "etf", "USD per share", "USD", "Emerging markets", ("alpha_vantage", "EEM"), ("finnhub", "EEM"),
       proxy_for="MSCI Emerging Markets", exchange="US", adjustment="Alpha Vantage daily close, unadjusted (price return).", priority=3),
    # Fixed income (FRED, end-of-day yields/spreads)
    *[_i(f"ust:{t.lower()}", f"US Treasury {label}", "fixed_income", "yield", "% yield", None, "United States", ("fred", f"DGS{t}"), exchange="UST", symbol=f"UST{t}",
         note="Constant-maturity market yield (Treasury via FRED). End-of-day.", priority=1)
      for t, label in [("1MO", "1M"), ("3MO", "3M"), ("6MO", "6M"), ("1", "1Y"), ("2", "2Y"), ("3", "3Y"), ("5", "5Y"), ("7", "7Y"), ("10", "10Y"), ("20", "20Y"), ("30", "30Y")]],
    _i("ust:tips10", "US 10Y Real Yield (TIPS)", "fixed_income", "yield", "% yield", None, "United States", ("fred", "DFII10"), symbol="DFII10", priority=2),
    _i("ust:be10", "US 10Y Breakeven Inflation", "fixed_income", "spread", "% (breakeven)", None, "United States", ("fred", "T10YIE"), symbol="T10YIE",
       note="Market-implied inflation compensation: nominal 10Y minus TIPS 10Y (FRED methodology).", priority=2),
    _i("spr:ig", "US Investment-Grade Corporate OAS", "fixed_income", "spread", "% spread", None, "United States", ("fred", "BAMLC0A0CM"), symbol="IG OAS",
       note="ICE BofA US Corporate Index option-adjusted spread.", priority=2),
    _i("spr:hy", "US High-Yield Corporate OAS", "fixed_income", "spread", "% spread", None, "United States", ("fred", "BAMLH0A0HYM2"), symbol="HY OAS",
       note="ICE BofA US High Yield Index option-adjusted spread.", priority=2),
    # Commodities
    _i("cmd:wti", "WTI Crude Oil (spot, Cushing)", "commodities", "commodity", "USD per barrel", "USD", "Global", ("fred", "DCOILWTICO"), symbol="WTI",
       note="Spot price (EIA via FRED), not a futures contract.", priority=1),
    _i("cmd:brent", "Brent Crude Oil (spot, Europe)", "commodities", "commodity", "USD per barrel", "USD", "Global", ("fred", "DCOILBRENTEU"), symbol="BRENT",
       note="Spot price (EIA via FRED), not a futures contract.", priority=1),
    _i("cmd:natgas", "Natural Gas (Henry Hub spot)", "commodities", "commodity", "USD per MMBtu", "USD", "United States", ("fred", "DHHNGSP"), symbol="HH",
       note="Spot price (EIA via FRED).", priority=1),
    _i("cmd:copper", "Copper (global price, monthly)", "commodities", "commodity", "USD per metric ton", "USD", "Global", ("fred", "PCOPPUSDM"), symbol="COPPER",
       note="IMF monthly average price — monthly frequency, not a daily quote.", priority=2),
    _i("cmd:gold", "Gold spot (XAU/USD)", "commodities", "commodity", "USD per troy ounce", "USD", "Global", ("eodhd", "XAUUSD.FOREX"), symbol="XAUUSD",
       note="Spot rate as supplied by EODHD forex feed.", priority=2),
    _i("cmd:silver", "Silver spot (XAG/USD)", "commodities", "commodity", "USD per troy ounce", "USD", "Global", ("eodhd", "XAGUSD.FOREX"), symbol="XAGUSD",
       note="Spot rate as supplied by EODHD forex feed.", priority=2),
    # FX (FRED H.10 noon buying rates, quoted as given)
    _i("fx:eurusd", "EUR/USD", "fx", "fx", "USD per EUR", "USD", "Global", ("fred", "DEXUSEU"), base="EUR", quote_ccy="USD", note="Fed H.10 noon buying rate in New York (weekly publication lag).", priority=1),
    _i("fx:gbpusd", "GBP/USD", "fx", "fx", "USD per GBP", "USD", "Global", ("fred", "DEXUSUK"), base="GBP", quote_ccy="USD", note="Fed H.10 noon buying rate.", priority=1),
    _i("fx:usdjpy", "USD/JPY", "fx", "fx", "JPY per USD", "JPY", "Global", ("fred", "DEXJPUS"), base="USD", quote_ccy="JPY", note="Fed H.10 noon buying rate.", priority=1),
    _i("fx:usdchf", "USD/CHF", "fx", "fx", "CHF per USD", "CHF", "Global", ("fred", "DEXSZUS"), base="USD", quote_ccy="CHF", note="Fed H.10 noon buying rate.", priority=1),
    _i("fx:usdcad", "USD/CAD", "fx", "fx", "CAD per USD", "CAD", "Global", ("fred", "DEXCAUS"), base="USD", quote_ccy="CAD", note="Fed H.10 noon buying rate.", priority=1),
    _i("fx:audusd", "AUD/USD", "fx", "fx", "USD per AUD", "USD", "Global", ("fred", "DEXUSAL"), base="AUD", quote_ccy="USD", note="Fed H.10 noon buying rate.", priority=1),
    _i("fx:usdcny", "USD/CNY", "fx", "fx", "CNY per USD", "CNY", "Global", ("fred", "DEXCHUS"), base="USD", quote_ccy="CNY", note="Fed H.10 noon buying rate.", priority=1),
    _i("fx:broad_usd", "Nominal Broad U.S. Dollar Index", "fx", "index", "index (Jan 2006=100)", None, "United States", ("fred", "DTWEXBGS"), symbol="TWEXB",
       proxy_for="US Dollar Index (DXY)", note="Fed trade-weighted broad dollar index — a different basket and methodology from ICE DXY.", priority=1),
    # Volatility
    _i("vol:vix", "CBOE Volatility Index (VIX)", "volatility", "volatility", "index points", None, "United States", ("fred", "VIXCLS"), symbol="VIX", note="Actual VIX close (CBOE via FRED).", priority=1),
    _i("vol:vxeem", "CBOE Emerging Markets ETF Volatility", "volatility", "volatility", "index points", None, "Emerging markets", ("fred", "VXEEMCLS"), symbol="VXEEM", priority=2),
    _i("vol:ovx", "CBOE Crude Oil ETF Volatility", "volatility", "volatility", "index points", None, "Global", ("fred", "OVXCLS"), symbol="OVX", priority=2),
    # Digital assets (informational)
    _i("cry:btc", "Bitcoin (Coinbase, USD)", "digital", "crypto", "USD per BTC", "USD", "Global", ("fred", "CBBTCUSD"), symbol="BTC", note="Coinbase daily price via FRED.", priority=2),
    _i("cry:eth", "Ethereum (Coinbase, USD)", "digital", "crypto", "USD per ETH", "USD", "Global", ("fred", "CBETHUSD"), symbol="ETH", note="Coinbase daily price via FRED.", priority=2),
    # Sector proxies (US Select Sector SPDR ETFs) + benchmark
    _i("etf:spy.us", "SPDR S&P 500 ETF", "sectors", "etf", "USD per share", "USD", "United States", ("eodhd", "SPY.US"), ("finnhub", "SPY"), proxy_for="S&P 500 (sector benchmark)",
       exchange="NYSE Arca", adjustment=ETF_ADJ, priority=1),
    *[_i(f"etf:{s.lower()}.us", f"{name} Select Sector SPDR ({s})", "sectors", "etf", "USD per share", "USD", "United States", ("eodhd", f"{s}.US"), ("finnhub", s),
         proxy_for=f"US {name} sector", exchange="NYSE Arca", adjustment=ETF_ADJ, sector=name, priority=1)
      for s, name in [("XLK", "Information Technology"), ("XLC", "Communication Services"), ("XLY", "Consumer Discretionary"), ("XLP", "Consumer Staples"),
                      ("XLF", "Financials"), ("XLV", "Health Care"), ("XLI", "Industrials"), ("XLE", "Energy"), ("XLB", "Materials"), ("XLU", "Utilities"),
                      ("XLRE", "Real Estate")]],
]
INSTRUMENT_MAP = {i["id"]: i for i in INSTRUMENTS}
SECTOR_BENCHMARK = "etf:spy.us"
CURVE = ["ust:1mo", "ust:3mo", "ust:6mo", "ust:1", "ust:2", "ust:3", "ust:5", "ust:7", "ust:10", "ust:20", "ust:30"]
CURVE_MONTHS = {"ust:1mo": 1, "ust:3mo": 3, "ust:6mo": 6, "ust:1": 12, "ust:2": 24, "ust:3": 36, "ust:5": 60, "ust:7": 84, "ust:10": 120, "ust:20": 240, "ust:30": 360}

# Macro series (FRED). transform: "yoy" = also show year-over-year % change computed from exact-date comparable observation.
def _s(sid, category, country="United States", transform=None, label=None):
    return {"id": sid, "category": category, "country": country, "transform": transform, "label": label}


MACRO = [
    _s("GDPC1", "growth", transform="yoy", label="Real GDP"), _s("GDP", "growth", label="Nominal GDP"), _s("A191RL1Q225SBEA", "growth", label="Real GDP growth (q/q annualized)"),
    _s("INDPRO", "growth", transform="yoy", label="Industrial production"),
    _s("CPIAUCSL", "inflation", transform="yoy", label="CPI"), _s("CPILFESL", "inflation", transform="yoy", label="Core CPI"),
    _s("PCEPI", "inflation", transform="yoy", label="PCE price index"), _s("PCEPILFE", "inflation", transform="yoy", label="Core PCE price index"),
    _s("PPIFIS", "inflation", transform="yoy", label="PPI final demand"), _s("T10YIE", "inflation", label="10Y breakeven inflation (market-implied)"),
    _s("UNRATE", "labor", label="Unemployment rate"), _s("PAYEMS", "labor", label="Nonfarm payrolls (level)"),
    _s("CES0500000003", "labor", transform="yoy", label="Average hourly earnings"), _s("ICSA", "labor", label="Initial jobless claims"),
    _s("JTSJOL", "labor", label="Job openings (JOLTS)"), _s("CIVPART", "labor", label="Labor force participation"),
    _s("DFF", "monetary", label="Federal funds effective rate"), _s("WALCL", "monetary", label="Fed balance sheet (total assets)"),
    _s("ECBDFR", "monetary", "Euro area", label="ECB deposit facility rate"),
    _s("IRSTCI01GBM156N", "monetary", "United Kingdom", label="UK overnight interbank rate (policy-rate proxy)"),
    _s("IRSTCI01JPM156N", "monetary", "Japan", label="Japan overnight call rate"), _s("IRSTCI01AUM156N", "monetary", "Australia", label="Australia overnight rate"),
    _s("IRSTCI01INM156N", "monetary", "India", label="India overnight rate"), _s("IRSTCI01BRM156N", "monetary", "Brazil", label="Brazil overnight rate"),
    _s("RSAFS", "consumer", transform="yoy", label="Retail sales"), _s("PCE", "consumer", transform="yoy", label="Personal consumption expenditures"),
    _s("UMCSENT", "consumer", label="UMich consumer sentiment"),
    _s("AMTMNO", "business", transform="yoy", label="Manufacturers' new orders"), _s("MANEMP", "business", label="Manufacturing employment"),
    _s("HOUST", "housing", label="Housing starts"), _s("PERMIT", "housing", label="Building permits"), _s("MORTGAGE30US", "housing", label="30Y mortgage rate"),
    _s("EXHOSLUSM495S", "housing", label="Existing home sales"),
    _s("BAMLC0A0CM", "credit", label="IG corporate OAS"), _s("BAMLH0A0HYM2", "credit", label="HY corporate OAS"), _s("NFCI", "credit", label="Chicago Fed NFCI"),
    _s("STLFSI4", "credit", label="St. Louis Fed Financial Stress Index"), _s("DRTSCILM", "credit", label="Banks tightening C&I loan standards"),
    _s("GFDEBTN", "fiscal", label="Federal debt (total public)"), _s("FYFSD", "fiscal", label="Federal surplus/deficit (fiscal year)"),
    _s("BOPGSTB", "trade", label="Trade balance (goods & services)"), _s("IMPGS", "trade", label="Imports"), _s("EXPGS", "trade", label="Exports"),
    _s("M2SL", "liquidity", transform="yoy", label="M2 money supply"), _s("WRESBAL", "liquidity", label="Reserve balances"), _s("RRPONTSYD", "liquidity", label="Overnight reverse repo"),
    _s("CP0000EZ19M086NEST", "inflation", "Euro area", transform="yoy", label="Euro area HICP"),
    _s("CLVMNACSCAB1GQEA19", "growth", "Euro area", transform="yoy", label="Euro area real GDP"),
    _s("LRHUTTTTGBM156S", "labor", "United Kingdom", label="UK unemployment rate"), _s("LRHUTTTTJPM156S", "labor", "Japan", label="Japan unemployment rate"),
    _s("LRHUTTTTCAM156S", "labor", "Canada", label="Canada unemployment rate"), _s("LRHUTTTTDEM156S", "labor", "Germany", label="Germany unemployment rate"),
]
MACRO_MAP = {s["id"]: s for s in MACRO}
CATEGORIES = {"growth": "Economic growth", "inflation": "Inflation", "labor": "Labor market", "monetary": "Monetary policy", "consumer": "Consumer activity",
              "business": "Business activity", "housing": "Housing", "credit": "Credit conditions", "fiscal": "Government finances",
              "trade": "International trade", "liquidity": "Liquidity"}
HIGH_IMPORTANCE_RELEASES = {"Consumer Price Index", "Employment Situation", "Gross Domestic Product", "Personal Income and Outlays", "FOMC Press Release",
                            "Producer Price Index", "Advance Monthly Sales for Retail and Food Services", "Job Openings and Labor Turnover Survey"}

# IMF World Economic Outlook (DataMapper). Countries: ISO3 → display; aggregates where IMF publishes them.
IMF_INDICATORS = {"NGDP_RPCH": ("Real GDP growth", "% change y/y"), "PCPIPCH": ("Inflation (average CPI)", "% change y/y"), "LUR": ("Unemployment rate", "% of labor force")}
IMF_COUNTRIES = {"USA": "United States", "EURO": "Euro area", "GBR": "United Kingdom", "CHN": "China", "JPN": "Japan", "CAN": "Canada", "AUS": "Australia",
                 "DEU": "Germany", "FRA": "France", "IND": "India", "BRA": "Brazil", "WEOWORLD": "World", "ADVEC": "Advanced economies", "OEMDC": "Emerging & developing economies"}
