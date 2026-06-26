"""
Self-contained HTML tear sheet report export.

Inline CSS only — no external dependencies. Suitable for download via st.download_button.
"""

from __future__ import annotations

import html
import re
from typing import Any, Dict, List, Optional


DISCLAIMER = "Educational research assistant, not investment advice."

SCORECARD_LABELS = [
    ("growth", "Growth"),
    ("profitability", "Profitability"),
    ("balance_sheet", "Balance Sheet"),
    ("cash_flow", "Cash Flow Quality"),
    ("valuation", "Valuation Comfort"),
    ("news_sentiment", "News Sentiment"),
]


def _esc(text: Any) -> str:
    if text is None:
        return "Data not available"
    return html.escape(str(text))


def _fmt_value(value, kind: str = "number") -> str:
    if value is None:
        return "Data not available"
    try:
        if kind == "pct":
            return f"{float(value):.1f}%"
        if kind == "ratio":
            return f"{float(value):.2f}"
        if kind == "times":
            return f"{float(value):.1f}×"
        if kind == "currency":
            v = float(value)
            if abs(v) >= 1e7:
                return f"₹{v/1e7:.2f} Cr"
            if abs(v) >= 1e5:
                return f"₹{v/1e5:.2f} L"
            return f"₹{v:,.0f}"
        if kind == "market_cap":
            v = float(value)
            if v >= 1e12:
                return f"₹{v/1e12:.2f} T"
            if v >= 1e7:
                return f"₹{v/1e7:.2f} Cr"
            return f"₹{v:,.0f}"
        if kind == "price":
            return f"₹{float(value):,.2f}"
        return str(value)
    except (TypeError, ValueError):
        return "Data not available"


def parse_memo_sections(memo: str) -> Dict[str, str]:
    """Extract ## sections from markdown memo into a lowercase-keyed dict."""
    sections: Dict[str, str] = {}
    current_key: Optional[str] = None
    lines: List[str] = []

    for line in memo.splitlines():
        if line.startswith("## "):
            if current_key is not None:
                sections[current_key] = "\n".join(lines).strip()
            current_key = line[3:].strip().lower()
            lines = []
        elif line.startswith("### "):
            continue
        else:
            lines.append(line)

    if current_key is not None:
        sections[current_key] = "\n".join(lines).strip()

    return sections


def _clean_memo_text(text: str) -> str:
    """Strip markdown emphasis for plain HTML paragraphs."""
    if not text:
        return "Data not available"
    t = re.sub(r"\*\*([^*]+)\*\*", r"\1", text)
    t = re.sub(r"\*([^*]+)\*", r"\1", t)
    t = re.sub(r"^---+\s*$", "", t, flags=re.MULTILINE)
    return t.strip() or "Data not available"


def grouped_metrics_tables(metrics: dict, snapshot: dict) -> Dict[str, List[tuple]]:
    """Return metric groupings matching the Key Metrics tab."""
    return {
        "Valuation": [
            ("P/E", _fmt_value(metrics.get("pe_ratio") or snapshot.get("trailing_pe"), "times")),
            ("P/B", _fmt_value(metrics.get("pb_ratio") or snapshot.get("price_to_book"), "times")),
            ("EV / EBITDA", _fmt_value(snapshot.get("ev_ebitda"), "times")),
            ("Dividend yield", _fmt_value(snapshot.get("dividend_yield"), "pct")),
        ],
        "Profitability": [
            ("Operating margin", _fmt_value(metrics.get("operating_margin"), "pct")),
            ("Net profit margin", _fmt_value(metrics.get("net_margin"), "pct")),
            ("ROE", _fmt_value(metrics.get("roe"), "pct")),
            ("ROCE", _fmt_value(metrics.get("roce"), "pct")),
        ],
        "Balance Sheet": [
            ("Debt / Equity", _fmt_value(metrics.get("debt_equity"), "ratio")),
            ("Interest coverage", _fmt_value(metrics.get("interest_coverage"), "times")),
            ("Cash & equivalents", _fmt_value(metrics.get("cash_and_equivalents"), "currency")),
        ],
        "Cash Flow": [
            ("CFO", _fmt_value(metrics.get("cfo"), "currency")),
            ("Free cash flow", _fmt_value(metrics.get("free_cash_flow"), "currency")),
            ("CFO / PAT", _fmt_value(metrics.get("cfo_pat_ratio"), "ratio")),
        ],
        "Growth": [
            ("Revenue growth", _fmt_value(metrics.get("revenue_growth"), "pct")),
            ("Net profit growth", _fmt_value(metrics.get("profit_growth"), "pct")),
            ("EPS growth", _fmt_value(metrics.get("eps_growth"), "pct")),
        ],
    }


def _metrics_table_html(groups: Dict[str, List[tuple]]) -> str:
    parts = []
    for title, rows in groups.items():
        rows_html = "".join(
            f"<tr><td>{_esc(m)}</td><td>{_esc(v)}</td></tr>" for m, v in rows
        )
        parts.append(
            f'<div class="card"><h3>{_esc(title)}</h3>'
            f'<table><thead><tr><th>Metric</th><th>Value</th></tr></thead>'
            f"<tbody>{rows_html}</tbody></table></div>"
        )
    return "\n".join(parts)


def _scorecard_table_html(scores: dict) -> str:
    rows = []
    for key, label in SCORECARD_LABELS:
        entry = scores.get(key, {})
        score = entry.get("score")
        score_txt = f"{score}/10" if score is not None else "N/A"
        rows.append(
            f"<tr><td>{_esc(label)}</td><td>{_esc(score_txt)}</td>"
            f"<td>{_esc(entry.get('rationale', 'Insufficient data'))}</td></tr>"
        )
    return (
        '<table class="scorecard"><thead><tr>'
        "<th>Component</th><th>Score</th><th>Rationale</th>"
        f"</tr></thead><tbody>{''.join(rows)}</tbody></table>"
    )


def _section_block(title: str, body: str) -> str:
    return (
        f'<div class="card"><h2>{_esc(title)}</h2>'
        f'<p>{_esc(_clean_memo_text(body))}</p></div>'
    )


SCENARIO_WARNING = "This is a simplified scenario model, not a price target or recommendation."


def _annual_history_html(annual: dict) -> str:
    if not annual or annual.get("dataframe") is None or annual["dataframe"].empty:
        return '<p>Annual financial history not available.</p>'
    df = annual["dataframe"]
    headers = "".join(f"<th>{_esc(c)}</th>" for c in df.columns)
    rows = []
    for idx in df.index:
        cells = "".join(f"<td>{_esc(df.loc[idx, c])}</td>" for c in df.columns)
        rows.append(f"<tr><td><strong>{_esc(idx)}</strong></td>{cells}</tr>")
    note = annual.get("note", "")
    return (
        f'<p class="meta">{_esc(note)}</p>'
        f'<table><thead><tr><th>Metric</th>{headers}</tr></thead>'
        f"<tbody>{''.join(rows)}</tbody></table>"
    )


def _moat_html(moat: dict) -> str:
    if not moat:
        return "<p>Data not available</p>"
    ev = "".join(f"<li>{_esc(e)}</li>" for e in moat.get("evidence", []))
    wk = "".join(f"<li>{_esc(w)}</li>" for w in moat.get("weakeners", []))
    return (
        f"<p><strong>Moat Strength:</strong> {_esc(moat.get('strength'))}</p>"
        f"<p><strong>Likely Moat Type:</strong> {_esc(moat.get('likely_moat_type'))}</p>"
        f"<p>{_esc(_clean_memo_text(moat.get('summary', '')))}</p>"
        f"<h3>Evidence</h3><ul>{ev}</ul>"
        f"<h3>What Could Weaken the Moat</h3><ul>{wk}</ul>"
    )


def _governance_html(governance_summary: str, checklist: list) -> str:
    rows = "".join(
        f"<tr><td>{_esc(i.get('flag'))}</td><td>{_esc(i.get('status'))}</td>"
        f"<td>{_esc(i.get('note'))}</td></tr>"
        for i in (checklist or [])
    )
    table = (
        '<table><thead><tr><th>Check</th><th>Status</th><th>Note</th></tr></thead>'
        f"<tbody>{rows}</tbody></table>"
        if rows
        else ""
    )
    return f"<p>{_esc(_clean_memo_text(governance_summary))}</p>{table}"


def _valuation_html(valuation_scenarios: dict) -> str:
    if not valuation_scenarios or not valuation_scenarios.get("computable"):
        msg = (
            valuation_scenarios.get("message", "Valuation scenario cannot be calculated.")
            if valuation_scenarios
            else "Data not available"
        )
        return f'<p>{_esc(msg)}</p><p class="meta">{_esc(SCENARIO_WARNING)}</p>'
    warn = valuation_scenarios.get("warning", SCENARIO_WARNING)
    rows = ""
    for s in valuation_scenarios.get("scenarios", []):
        ud = s.get("upside_downside_pct")
        ud_txt = f"{ud:+.1f}%" if ud is not None else "Data not available"
        feps = s.get("future_eps")
        impl = s.get("implied_value")
        rows += (
            f"<tr><td>{_esc(s.get('case'))}</td>"
            f"<td>{_esc(s.get('growth_rate_pct'))}%</td>"
            f"<td>{_esc(s.get('exit_pe'))}×</td>"
            f"<td>{_esc(f'₹{feps:.2f}' if feps else 'N/A')}</td>"
            f"<td>{_esc(f'₹{impl:,.2f}' if impl else 'N/A')}</td>"
            f"<td>{_esc(ud_txt)}</td></tr>"
        )
    return (
        f'<p class="meta">{_esc(warn)}</p>'
        f"<p>Horizon: {valuation_scenarios.get('years', 3)} years · "
        f"Current EPS: {_esc(valuation_scenarios.get('current_eps'))}</p>"
        '<table><thead><tr><th>Case</th><th>Growth</th><th>Exit P/E</th>'
        "<th>Future EPS</th><th>Implied Value</th><th>Upside/Downside</th>"
        f"</tr></thead><tbody>{rows}</tbody></table>"
    )


def _growth_sections_html(growth_commentary: str) -> str:
    if not growth_commentary:
        return "<p>Data not available</p>"
    sections = parse_memo_sections(growth_commentary)
    parts = []
    for key, body in sections.items():
        if key.startswith("rule-based") or "disclaimer" in key.lower():
            continue
        parts.append(
            f'<div class="card"><h3>{_esc(key.title())}</h3>'
            f"<p>{_esc(_clean_memo_text(body))}</p></div>"
        )
    return "\n".join(parts) if parts else f"<p>{_esc(_clean_memo_text(growth_commentary))}</p>"


def generate_html_report(
    company_data: dict,
    metrics: dict,
    scores: dict,
    memo: str,
    v2: Optional[dict] = None,
) -> str:
    """
    Build a self-contained HTML tear sheet string.

    company_data: ticker, name, sector, industry, price, market_cap,
                  final_category, risk_level, sentiment_summary, snapshot fields.
    """
    v2 = v2 or {}
    annual = v2.get("annual_history") or {}
    moat = v2.get("moat") or {}
    governance_summary = v2.get("governance_summary") or ""
    governance_checklist = v2.get("governance_checklist") or []
    valuation_scenarios = v2.get("valuation") or {}
    growth_commentary = v2.get("growth_commentary") or ""

    sections = parse_memo_sections(memo)
    groups = grouped_metrics_tables(metrics, snapshot := company_data.get("snapshot", {}))

    name = company_data.get("name") or snapshot.get("name") or company_data.get("ticker", "")
    ticker = company_data.get("ticker", "")
    sentiment_line = company_data.get("sentiment_summary", "")

    quick_verdict = sections.get("quick verdict", "")
    growth = sections.get("growth interpretation", "")
    profitability = sections.get("profitability interpretation", "")
    balance = sections.get("balance sheet interpretation", "")
    cashflow = sections.get("cash flow interpretation", "")
    valuation_interp = sections.get("valuation interpretation", "")
    risks = sections.get("key risks", "")
    rerate = sections.get("what can re-rate the stock", "")
    final_cat = sections.get("final category", company_data.get("final_category", ""))

    snapshot_rows = [
        ("Company", name),
        ("Ticker", ticker),
        ("Sector", company_data.get("sector") or snapshot.get("sector")),
        ("Industry", company_data.get("industry") or snapshot.get("industry")),
        ("Current price", _fmt_value(company_data.get("current_price") or snapshot.get("current_price"), "price")),
        ("Market cap", _fmt_value(company_data.get("market_cap") or snapshot.get("market_cap"), "market_cap")),
        ("52-week high", _fmt_value(snapshot.get("fifty_two_week_high"), "price")),
        ("52-week low", _fmt_value(snapshot.get("fifty_two_week_low"), "price")),
        ("Final category", company_data.get("final_category")),
        ("Risk level", company_data.get("risk_level")),
    ]
    snap_html = "".join(
        f"<tr><td>{_esc(k)}</td><td>{_esc(v)}</td></tr>" for k, v in snapshot_rows
    )

    css = """
    * { box-sizing: border-box; }
    body { font-family: Georgia, 'Times New Roman', serif; color: #1a1a2e; background: #f4f6f9;
           margin: 0; padding: 24px; line-height: 1.55; }
    .wrap { max-width: 900px; margin: 0 auto; }
    h1 { font-size: 1.6rem; margin: 0 0 4px; color: #0f2744; }
    .subtitle { color: #5a6a7a; font-size: 0.95rem; margin-bottom: 12px; }
    .disclaimer { background: #fff8e6; border: 1px solid #e6c200; border-radius: 6px;
                  padding: 10px 14px; font-size: 0.85rem; margin: 16px 0; }
    .card { background: #fff; border: 1px solid #dde3ea; border-radius: 8px;
            padding: 16px 18px; margin-bottom: 16px; box-shadow: 0 1px 3px rgba(0,0,0,.06); }
    h2 { font-size: 1.1rem; color: #0f2744; margin: 0 0 10px; border-bottom: 1px solid #e8ecf0; padding-bottom: 6px; }
    h3 { font-size: 0.95rem; color: #2c4a6e; margin: 0 0 8px; }
    table { width: 100%; border-collapse: collapse; font-size: 0.9rem; }
    th, td { border: 1px solid #dde3ea; padding: 7px 10px; text-align: left; }
    th { background: #eef2f7; font-weight: 600; }
    tr:nth-child(even) td { background: #fafbfc; }
    .scorecard td:nth-child(2) { width: 72px; white-space: nowrap; }
    p { margin: 0; white-space: pre-wrap; }
    .meta { font-size: 0.8rem; color: #7a8794; margin-top: 20px; }
    ul { margin: 4px 0; padding-left: 20px; }
    """

    risks_html = _clean_memo_text(risks)
    if risks_html.startswith("- "):
        items = [ln.lstrip("- ").strip() for ln in risks_html.splitlines() if ln.strip()]
        risks_body = "<ul>" + "".join(f"<li>{_esc(i)}</li>" for i in items) + "</ul>"
    else:
        risks_body = f"<p>{_esc(risks_html)}</p>"

    rerate_html = _clean_memo_text(rerate)
    if rerate_html.startswith("- "):
        items = [ln.lstrip("- ").strip() for ln in rerate_html.splitlines() if ln.strip()]
        rerate_body = "<ul>" + "".join(f"<li>{_esc(i)}</li>" for i in items) + "</ul>"
    else:
        rerate_body = f"<p>{_esc(rerate_html)}</p>"

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{_esc(name)} — Tear Sheet Report</title>
<style>{css}</style>
</head>
<body>
<div class="wrap">
  <h1>Indian Equity Tear Sheet Report</h1>
  <p class="subtitle">{_esc(name)} ({_esc(ticker)})</p>
  <div class="disclaimer">{_esc(DISCLAIMER)}</div>

  <div class="card">
    <h2>Company Snapshot</h2>
    <table><tbody>{snap_html}</tbody></table>
  </div>

  {_section_block("Quick Verdict", quick_verdict)}

  <div class="card">
    <h2>Annual Financial History</h2>
    {_annual_history_html(annual)}
  </div>

  <div class="card">
    <h2>Key Metrics</h2>
    {_metrics_table_html(groups)}
  </div>

  <div class="card">
    <h2>Scorecard</h2>
    {_scorecard_table_html(scores)}
    {f'<p class="meta">News sentiment summary: {_esc(sentiment_line)}</p>' if sentiment_line else ''}
  </div>

  <div class="card"><h2>Moat &amp; Competitive Advantage</h2>{_moat_html(moat)}</div>

  <div class="card"><h2>Promoter &amp; Governance</h2>{_governance_html(governance_summary, governance_checklist)}</div>

  <div class="card"><h2>Scenario-Based Valuation Range</h2>{_valuation_html(valuation_scenarios)}</div>

  <div class="card"><h2>Future Growth &amp; Scalability</h2>{_growth_sections_html(growth_commentary)}</div>

  {_section_block("Growth Interpretation", growth)}
  {_section_block("Profitability Interpretation", profitability)}
  {_section_block("Balance Sheet Interpretation", balance)}
  {_section_block("Cash Flow Interpretation", cashflow)}
  {_section_block("Valuation Interpretation", valuation_interp)}

  <div class="card"><h2>Key Risks</h2>{risks_body}</div>
  <div class="card"><h2>What Can Re-rate the Stock</h2>{rerate_body}</div>
  {_section_block("Final Category", final_cat)}

  <div class="disclaimer">{_esc(DISCLAIMER)}</div>
  <p class="meta">Generated by AI Indian Equity Tear Sheet Generator. Public data only.</p>
</div>
</body>
</html>"""
