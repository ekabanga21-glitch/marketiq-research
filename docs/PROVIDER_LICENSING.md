# Provider Licensing Register (not legal advice)

This is a working summary of provider terms and account plans as the developer understands them. **None of it is a legal clearance.** Every row marked "Verify" must be checked against the provider's current official terms before relying on it.

**Default rule:** treat every dataset as personal, non-commercial and internal use only. Professional, client-facing or redistributed use is **not approved**.

| Provider | Plan in use | Personal / non-commercial | Professional / commercial | Storage | Attribution | Redistribution and display | Usage limits | Status |
|---|---|---|---|---|---|---|---|---|
| Finnhub | Free | Free plan is for personal use | Requires a paid commercial licence | Caching for own use is assumed | Attribution required when displayed | Redistribution prohibited without a licence | 60 requests/min; app cap 2000/day | Verify |
| FRED (St. Louis Fed) | Free API key | Permitted, subject to the FRED API terms | Generally permitted for FRED-owned series, but many series belong to third parties (e.g. ICE BofA spreads, S&P/Dow Jones indices, CBOE VIX, Wilshire, EIA/IMF commodity prices), each with its own copyright and permission needs | Permitted for own use | Cite FRED and the original source | Third-party series cannot be redistributed without the owner's permission | App cap 1500/day | Verify per series. ICE BofA spread series already return 403 |
| EODHD | Free | Personal use | Paid licence needed | Own use | Attribution expected | Redistribution prohibited | About 20 calls/day; 1 year of history | Verify |
| Alpha Vantage | Free | Personal use | Commercial terms are unclear on the free tier | Own use | Not specified | Redistribution prohibited | 25 requests/day; app cap 20 | Ambiguous. Verify |
| IMF (WEO / DataMapper) | Public API | Permitted | Generally permitted with attribution; some datasets restricted | Permitted | Cite the IMF | Check each dataset | App cap 30/day | Verify |
| SEC EDGAR | Public | Permitted | Permitted (US government data) | Permitted | Source URL is preserved | Filings are public; third-party exhibits may carry their own rights | Fair access: 10 requests/s with a declared User-Agent | Low risk |
| OpenAI | API key present; **not activated** (release gate) | Under the OpenAI business terms, output belongs to the customer | Permitted under the business terms | Not applicable | Not applicable | Must follow the usage policies | Budget caps $0.25/day and $5/month | Not in use |
| Official RSS feeds (publishers and agencies) | Public feeds | Headlines and links for personal reading | Publisher copyright applies | Only headline, short description and link are stored | Publisher name and link are shown | Full text is never stored or republished | Feed etiquette | Verify per feed |

**Consequence:** MarketIQ may only be described as a **private, personal-use research tool**. It must not be presented as approved for professional, commercial or client-facing use.
