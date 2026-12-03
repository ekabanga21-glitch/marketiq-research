"""Documented, tested research calculations. None = unavailable; "NM" = not meaningful (unsuitable denominator)."""
import math
from datetime import date, timedelta

from marketiq.markets import calc

NM = "NM"
FINANCIAL_SIC = [(6000, 6199, "bank"), (6200, 6299, "broker"), (6300, 6411, "insurer"), (6798, 6798, "reit")]
NOT_FOR_FINANCIALS = {"gross_margin", "current_ratio", "net_debt", "net_debt_ebitda", "interest_coverage", "roic", "enterprise_value", "ev_revenue", "ev_ebitda", "ev_ebit"}


def industry_type(sic) -> str | None:
    try:
        s = int(sic)
    except (TypeError, ValueError):
        return None
    return next((t for lo, hi, t in FINANCIAL_SIC if lo <= s <= hi), None)


def div(a, b, positive_denominator=True):
    if a is None or b is None:
        return None
    if b == 0 or (positive_denominator and b < 0):
        return NM
    return a / b


def growth(cur, prev):
    if cur is None or prev is None:
        return None
    return NM if prev <= 0 else (cur / prev - 1) * 100


def _v(stmts, m, p):
    x = stmts["metrics"].get(m, {}).get(p)
    return x["value"] if x else None


def avg(stmts, m, p, prev):
    a, b = _v(stmts, m, p), _v(stmts, m, prev) if prev else None
    return (a + b) / 2 if a is not None and b is not None else None


def ratios(stmts: dict, sic=None) -> dict:
    ps, out = stmts["periods"], {}
    ind = industry_type(sic)
    for i, p in enumerate(ps):
        prev = ps[i - 1] if i else None
        g = lambda m: _v(stmts, m, p)  # noqa: E731
        rev, ni, oi = g("revenue"), g("net_income"), g("operating_income")
        gp = g("gross_profit") if g("gross_profit") is not None else (rev - g("cost_of_revenue") if rev is not None and g("cost_of_revenue") is not None else None)
        ocf, capex = g("operating_cash_flow"), g("capex")
        fcf = ocf - capex if ocf is not None and capex is not None else None
        debt = g("short_term_debt") + g("long_term_debt") if g("long_term_debt") is not None and g("short_term_debt") is not None else None
        da = g("depreciation_amortization")
        ebitda = oi + da if oi is not None and da is not None else None
        tax_rate = div(g("income_tax"), g("pretax_income"))
        tax_rate = tax_rate if isinstance(tax_rate, float) and 0 <= tax_rate <= 0.5 else None
        invested = avg(stmts, "equity", p, prev)
        prev_debt = None
        if prev and _v(stmts, "long_term_debt", prev) is not None and _v(stmts, "short_term_debt", prev) is not None:
            prev_debt = _v(stmts, "short_term_debt", prev) + _v(stmts, "long_term_debt", prev)
        avg_ic = (invested + (debt + prev_debt) / 2 - avg(stmts, "cash", p, prev)) if invested is not None and debt is not None and prev_debt is not None and avg(stmts, "cash", p, prev) is not None else None
        r = {"gross_margin": div(gp, rev), "operating_margin": div(oi, rev), "net_margin": div(ni, rev), "fcf_margin": div(fcf, rev), "free_cash_flow": fcf,
             "revenue_growth": growth(rev, _v(stmts, "revenue", prev)) if prev else None,
             "eps_growth": growth(g("eps_diluted"), _v(stmts, "eps_diluted", prev)) if prev else None,
             "operating_income_growth": growth(oi, _v(stmts, "operating_income", prev)) if prev else None,
             "fcf_growth": None, "roa": div(ni, avg(stmts, "total_assets", p, prev)), "roe": div(ni, avg(stmts, "equity", p, prev)),
             "roic": div(oi * (1 - tax_rate), avg_ic) if oi is not None and tax_rate is not None else None,
             "current_ratio": div(g("current_assets"), g("current_liabilities")), "debt_to_equity": div(debt, g("equity")),
             "net_debt": debt - g("cash") if debt is not None and g("cash") is not None else None, "ebitda": ebitda,
             "net_debt_ebitda": div(debt - g("cash"), ebitda) if debt is not None and g("cash") is not None else None,
             "interest_coverage": div(oi, g("interest_expense"))}
        if prev and out.get(prev, {}).get("free_cash_flow") is not None and fcf is not None:
            r["fcf_growth"] = growth(fcf, out[prev]["free_cash_flow"])
        for k in ("gross_margin", "operating_margin", "net_margin", "fcf_margin", "roa", "roe", "roic"):
            if isinstance(r[k], float):
                r[k] *= 100
        if ind:
            r.update({k: "N/A for industry" for k in NOT_FOR_FINANCIALS if k in r})
        out[p] = r
    return out


def valuation(stmts: dict, price: float | None, shares: float | None, sic=None) -> dict:
    if not stmts["periods"] or price is None or shares is None:
        return {"available": False, "reason": "Requires a stored price and SEC shares outstanding"}
    p = stmts["periods"][-1]
    r = ratios(stmts, sic)[p]
    g = lambda m: _v(stmts, m, p)  # noqa: E731
    mcap = price * shares
    debt = g("short_term_debt") + g("long_term_debt") if g("long_term_debt") is not None and g("short_term_debt") is not None else None
    ev = mcap + debt - g("cash") if debt is not None and g("cash") is not None and not industry_type(sic) else None
    ebit, ebitda, fcf = g("operating_income"), r["ebitda"], r["free_cash_flow"]
    return {"available": True, "fiscal_period": p, "market_cap": mcap, "enterprise_value": ev if ev is not None else ("N/A for industry" if industry_type(sic) else None),
            "pe": div(price, g("eps_diluted")), "ps": div(mcap, g("revenue")), "pb": div(mcap, g("equity")),
            "ev_revenue": div(ev, g("revenue")) if ev is not None else None, "ev_ebitda": div(ev, ebitda) if ev is not None and isinstance(ebitda, (int, float)) else None,
            "ev_ebit": div(ev, ebit) if ev is not None else None, "p_fcf": div(mcap, fcf) if isinstance(fcf, (int, float)) else None,
            "fcf_yield": (fcf / mcap * 100) if isinstance(fcf, (int, float)) and mcap else None,
            "method": "Market cap = stored price × SEC shares outstanding (cover page). EV (simplified) = market cap + total debt − cash; preferred equity, "
                      "non-controlling interests and leases are NOT included. Multiples use the latest fiscal year (not TTM); P/E uses diluted GAAP EPS."}


# ---------- Plain-vanilla fixed-rate bonds (settlement assumed on a coupon date; no accrued interest) ----------
def bond_cashflows(face, coupon_rate, freq, years, redemption=None):
    n = round(years * freq)
    if abs(years * freq - n) > 1e-6:
        raise ValueError("Maturity must fall on a coupon date (whole number of coupon periods); broken periods and accrued interest are not supported")
    if n < 1:
        raise ValueError("Maturity must be at least one coupon period after settlement")
    c = face * coupon_rate / 100 / freq
    return [(k / freq, c + ((redemption if redemption is not None else face) if k == n else 0)) for k in range(1, n + 1)]


def bond_price(cfs, ytm_pct, freq):
    y = ytm_pct / 100 / freq
    return sum(cf / (1 + y) ** (t * freq) for t, cf in cfs)


def bond_ytm(cfs, price, freq):
    lo, hi = -0.99 * freq * 100 + 1e-6, 100.0
    for _ in range(200):
        mid = (lo + hi) / 2
        if bond_price(cfs, mid, freq) > price:
            lo = mid
        else:
            hi = mid
        if hi - lo < 1e-10:
            break
    ytm = (lo + hi) / 2
    if abs(bond_price(cfs, ytm, freq) - price) > 1e-6 * max(price, 1):
        raise ValueError("Yield solver did not converge")
    return ytm


def bond_analytics(face, coupon_rate, freq, years, price=None, ytm=None, redemption=None):
    cfs = bond_cashflows(face, coupon_rate, freq, years, redemption)
    if ytm is None:
        ytm = bond_ytm(cfs, price, freq)
    p = bond_price(cfs, ytm, freq)
    y = ytm / 100 / freq
    pv = [(t, cf / (1 + y) ** (t * freq)) for t, cf in cfs]
    mac = sum(t * v for t, v in pv) / p
    mod = mac / (1 + y)
    conv = sum(cf * (t * freq) * (t * freq + 1) / (1 + y) ** (t * freq + 2) for t, cf in cfs) / p / freq ** 2
    sens = [{"shift_bp": s, "price": bond_price(cfs, ytm + s / 100, freq), "duration_convexity_estimate": p * (1 - mod * s / 1e4 + 0.5 * conv * (s / 1e4) ** 2)}
            for s in (-200, -100, -50, 50, 100, 200)]
    return {"price": p, "ytm_pct": ytm, "current_yield_pct": face * coupon_rate / freq * freq / p, "macaulay_duration": mac, "modified_duration": mod,
            "convexity": conv, "dv01": mod * p * 1e-4, "cash_flows": [{"t_years": t, "amount": cf} for t, cf in cfs], "sensitivity": sens,
            "assumptions": f"Plain-vanilla fixed-rate bullet bond; settlement on a coupon date (no accrued interest, clean = dirty); {freq} coupons/year; "
                           "periodic compounding at yield/frequency; time measured in coupon periods (30/360-style). Not valid for callable, floating or distressed bonds."}


# ---------- Hypothetical model portfolios ----------
def returns(values):
    return [b / a - 1 for a, b in zip(values, values[1:]) if a]


def stdev(x):
    if len(x) < 2:
        return None
    m = sum(x) / len(x)
    return math.sqrt(sum((v - m) ** 2 for v in x) / (len(x) - 1))


def max_drawdown(values):
    peak, mdd = values[0], 0.0
    for v in values:
        peak = max(peak, v)
        mdd = min(mdd, v / peak - 1)
    return mdd * 100


def corr(a, b):
    sa, sb = stdev(a), stdev(b)
    if not sa or not sb or len(a) != len(b):
        return None
    ma, mb = sum(a) / len(a), sum(b) / len(b)
    return sum((x - ma) * (y - mb) for x, y in zip(a, b)) / (len(a) - 1) / sa / sb


def missed_weekdays(a: str, b: str) -> int:
    d0, d1 = date.fromisoformat(a), date.fromisoformat(b)
    return sum(1 for k in range(1, (d1 - d0).days) if (d0 + timedelta(days=k)).weekday() < 5)


def consecutive_sessions(dates: list[str], mic: str = "XNYS") -> list[bool] | None:
    """[i] True when dates[i-1] -> dates[i] are adjacent verified sessions of the exchange calendar (published schedules via exchange_calendars).
    Unverifiable ranges return None so callers suppress daily metrics instead of guessing."""
    import exchange_calendars as xc
    try:
        sessions = [d.date().isoformat() for d in xc.get_calendar(mic).sessions_in_range(dates[0], dates[-1])]
    except Exception:  # outside the calendar's published range
        return None
    idx = {d: n for n, d in enumerate(sessions)}
    return [False] + [a in idx and b in idx and idx[b] - idx[a] == 1 for a, b in zip(dates, dates[1:])]


MIN_RETURNS = 59


def risk_metrics(port_vals, bench_vals, rf_daily: float | None, periods_per_year=252, dates=None, calendar_issue: str | None = None):
    out = {"observations": len(port_vals), "max_drawdown_pct": max_drawdown(port_vals), "cumulative_return_pct": (port_vals[-1] / port_vals[0] - 1) * 100,
           "annualized_volatility_pct": None}
    if calendar_issue:  # volatility, beta, Sharpe, tracking error and information ratio all depend on verified daily sessions
        out["risk_note"] = calendar_issue + " Period price return and drawdown remain shown."
        if bench_vals:
            out["benchmark_return_pct"] = (bench_vals[-1] / bench_vals[0] - 1) * 100
        return out
    adj = consecutive_sessions(dates) if dates else None
    ok = [i for i in range(1, len(port_vals)) if adj and adj[i]] if dates else list(range(1, len(port_vals)))
    if len(ok) < MIN_RETURNS or len(ok) < 0.95 * (len(port_vals) - 1):
        out["risk_note"] = (f"Risk metrics suppressed: only {len(ok)} of {len(port_vals) - 1} returns are between consecutive verified NYSE sessions "
                            f"(exchange_calendars schedule); missing or unverifiable sessions are not treated as one-day returns. "
                            f"Period price return and drawdown remain shown. International exchange calendars are deferred.")
        if bench_vals:
            out["benchmark_return_pct"] = (bench_vals[-1] / bench_vals[0] - 1) * 100
        return out
    pr = [port_vals[i] / port_vals[i - 1] - 1 for i in ok]
    sd = stdev(pr)
    out["annualized_volatility_pct"] = sd * math.sqrt(periods_per_year) * 100 if sd is not None else None
    if bench_vals:
        br = [bench_vals[i] / bench_vals[i - 1] - 1 for i in ok]
        c = corr(pr, br)
        active = [a - b for a, b in zip(pr, br)]
        te = stdev(active)
        out.update(correlation=c, beta=c * sd / stdev(br) if c is not None else None,
                   tracking_error_pct=te * math.sqrt(periods_per_year) * 100 if te is not None else None,
                   information_ratio=(sum(active) / len(active) * periods_per_year) / (te * math.sqrt(periods_per_year)) if te else None,
                   benchmark_return_pct=(bench_vals[-1] / bench_vals[0] - 1) * 100)
    if rf_daily is not None and sd:  # undefined for zero volatility
        out["sharpe"] = (sum(pr) / len(pr) - rf_daily) * periods_per_year / (sd * math.sqrt(periods_per_year))
    return out


def buy_and_hold(series: dict, weights: dict, cash_weight: float, initial: float):
    dates, vals, dropped = calc.align(series)
    if len(dates) < 2:
        return None
    units = {k: initial * weights[k] / 100 / v[0] for k, v in vals.items()}
    cash = initial * cash_weight / 100
    return {"dates": dates, "values": [cash + sum(units[k] * vals[k][i] for k in vals) for i in range(len(dates))], "dropped": dropped,
            "start": dates[0], "end": dates[-1]}


def days_between(a: str, b: str) -> int:
    return (date.fromisoformat(b) - date.fromisoformat(a)).days
