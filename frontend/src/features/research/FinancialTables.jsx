import { useState } from "react";
import { useWorkspace } from "@/context/WorkspaceContext";
import { formatNumber } from "@/lib/format";
import { LineSeries } from "@/features/markets/HistoryChart";
import { Tabs } from "@/features/markets/MarketsPage";

const fmt = (v, locale) => (v == null ? "—" : Math.abs(v) >= 1e9 ? `${formatNumber(v / 1e9, locale, 2)}B` : Math.abs(v) >= 1e6 ? `${formatNumber(v / 1e6, locale, 1)}M` : formatNumber(v, locale, 2));
const LABELS = { revenue: "Revenue", cost_of_revenue: "Cost of revenue", gross_profit: "Gross profit", operating_expenses: "Operating expenses", operating_income: "Operating income",
  interest_expense: "Interest expense", pretax_income: "Pretax income", income_tax: "Income tax", net_income: "Net income", eps_basic: "EPS basic", eps_diluted: "EPS diluted",
  shares_basic: "Wtd. shares basic", shares_diluted: "Wtd. shares diluted", cash: "Cash & equivalents", current_assets: "Current assets", total_assets: "Total assets",
  current_liabilities: "Current liabilities", short_term_debt: "Short-term debt", long_term_debt: "Long-term debt", total_liabilities: "Total liabilities", equity: "Shareholders' equity",
  operating_cash_flow: "Operating cash flow", investing_cash_flow: "Investing cash flow", financing_cash_flow: "Financing cash flow", capex: "Capital expenditures (payments)",
  depreciation_amortization: "D&A", dividends_paid: "Dividends paid", share_repurchases: "Share repurchases" };

export function Financials({ r }) {
  const { locale } = useWorkspace();
  const [freq, setFreq] = useState("annual");
  const s = freq === "annual" ? r.statements_annual : r.statements_quarterly;
  if (!s?.periods?.length) return <p className="text-xs text-mq-muted">No SEC XBRL statements cached — press Load data (US SEC filers only).</p>;
  const chart = s.periods.map((p) => ({ date: p, Revenue: s.metrics.revenue?.[p]?.value ?? null, "Operating income": s.metrics.operating_income?.[p]?.value ?? null }));
  return (
    <div className="space-y-3" data-testid="asset-financials">
      <Tabs tabs={[["annual", "Annual (10-K)"], ["quarterly", "Quarterly"]]} value={freq} onChange={setFreq} testId="fin-freq" />
      <LineSeries data={chart} keys={["Revenue", "Operating income"]} height={200} />
      {["income", "balance", "cash_flow"].map((st) => (
        <div key={st} className="overflow-x-auto">
          <p className="mq-eyebrow mt-2">{st === "income" ? "Income statement" : st === "balance" ? "Balance sheet" : "Cash flow statement"}</p>
          <table className="w-full text-xs" data-testid={`fin-table-${st}`}>
            <thead className="text-[10px] text-mq-muted"><tr><th className="text-left">USD</th>{s.periods.map((p) => <th key={p} className="text-right">{p}</th>)}</tr></thead>
            <tbody>{Object.keys(LABELS).filter((m) => s.statement_of[m] === st).map((m) => (
              <tr key={m} className="border-t border-mq-line/60"><td className="py-0.5">{LABELS[m]}</td>
                {s.periods.map((p) => { const c = s.metrics[m]?.[p]; return <td key={p} className="mq-num text-right" title={c ? `${c.concept} · ${c.form} filed ${c.filed} · ${c.accn}${c.derived ? ` · derived: ${c.derived}` : ""}` : "Not reported / unmapped"}>
                  {c ? fmt(c.value, locale) : <span className="text-mq-muted">n/a</span>}{c?.derived && <sup className="text-mq-warn">d</sup>}</td>; })}</tr>))}</tbody>
          </table>
        </div>
      ))}
      <p className="text-[10px] text-mq-muted">SEC XBRL company facts; latest-filed value per period (amendments win). n/a = not reported or not mappable (never zero). <sup>d</sup> = standalone quarter derived from year-to-date facts. Hover a value for concept and filing. Capex shown as reported payments (positive).</p>
    </div>
  );
}

const RLAB = { gross_margin: ["Gross margin", "%"], operating_margin: ["Operating margin", "%"], net_margin: ["Net margin", "%"], fcf_margin: ["FCF margin", "%"],
  revenue_growth: ["Revenue growth", "%"], eps_growth: ["EPS growth (diluted)", "%"], operating_income_growth: ["Operating income growth", "%"], fcf_growth: ["FCF growth", "%"],
  roa: ["ROA (avg assets)", "%"], roe: ["ROE (avg equity)", "%"], roic: ["ROIC (NOPAT / avg invested capital)", "%"], current_ratio: ["Current ratio", "x"],
  debt_to_equity: ["Debt / equity", "x"], net_debt: ["Net debt", "$"], free_cash_flow: ["Free cash flow (OCF − capex)", "$"], ebitda: ["EBITDA (op. income + D&A)", "$"],
  net_debt_ebitda: ["Net debt / EBITDA", "x"], interest_coverage: ["Interest coverage (EBIT / interest)", "x"] };

const cell = (v, u, locale) => (v == null ? <span className="text-mq-muted">n/a</span> : typeof v === "string" ? <span className="text-mq-muted">{v}</span> : u === "$" ? fmt(v, locale) : `${formatNumber(v, locale, 2)}${u === "%" ? "%" : "x"}`);

export function RatiosTable({ ratios, industry }) {
  const { locale } = useWorkspace();
  if (!ratios) return null;
  const ps = Object.keys(ratios);
  return (
    <div className="overflow-x-auto" data-testid="asset-ratios">
      <p className="mq-eyebrow">Calculated fundamental ratios (annual){industry ? ` — ${industry}: industrial-company metrics marked N/A` : ""}</p>
      <table className="w-full text-xs"><thead className="text-[10px] text-mq-muted"><tr><th className="text-left">Metric</th>{ps.map((p) => <th key={p} className="text-right">{p}</th>)}</tr></thead>
        <tbody>{Object.entries(RLAB).map(([k, [l, u]]) => <tr key={k} className="border-t border-mq-line/60"><td className="py-0.5">{l}</td>{ps.map((p) => <td key={p} className="mq-num text-right">{cell(ratios[p][k], u, locale)}</td>)}</tr>)}</tbody></table>
      <p className="text-[10px] text-mq-muted">All ratios calculated by MarketIQ from SEC facts. NM = not meaningful (zero/negative denominator). ROIC uses the effective tax rate only when 0–50%; invested capital = equity + debt − cash (averages).</p>
    </div>
  );
}

export function ValuationTable({ v }) {
  const { locale } = useWorkspace();
  if (!v?.available) return <p className="text-xs text-mq-muted">{v?.reason || "Valuation unavailable."}</p>;
  const rows = [["Market cap", v.market_cap, "$"], ["Enterprise value (simplified)", v.enterprise_value, "$"], ["P/E", v.pe, "x"], ["P/S", v.ps, "x"], ["P/B", v.pb, "x"],
    ["EV/Revenue", v.ev_revenue, "x"], ["EV/EBITDA", v.ev_ebitda, "x"], ["EV/EBIT", v.ev_ebit, "x"], ["Price/FCF", v.p_fcf, "x"], ["FCF yield", v.fcf_yield, "%"]];
  return (
    <div data-testid="asset-valuation">
      <p className="mq-eyebrow">Valuation (fiscal year {v.fiscal_period})</p>
      <div className="grid grid-cols-2 gap-x-6 gap-y-0.5 text-xs sm:grid-cols-5">{rows.map(([l, x, u]) => <p key={l}>{l}: <b className="mq-num">{cell(x, u, locale)}</b></p>)}</div>
      <p className="mt-1 text-[10px] text-mq-muted">{v.method}</p>
    </div>
  );
}
