"""
AI Indian Equity Tear Sheet Generator — Streamlit application.

Flow: fetch → calculate (Python) → score (Python) → sentiment → synthesis (Gemini or rule-based).
"""

from __future__ import annotations

import html as html_module

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from modules import calculations as calc
from modules.ai_synthesis import (
    GeminiSynthesisError,
    generate_growth_commentary,
    generate_memo as generate_ai_memo,
)
from modules.annual_history import build_annual_history, style_annual_history_table
from modules.data_fetch import fetch_financials, fetch_news, fetch_snapshot, normalise_ticker
from modules.explain_rulebased import generate_rulebased_memo
from modules.governance import (
    build_governance_summary,
    build_research_links,
    extract_officers,
    fetch_promoter_news_categories,
    governance_checklist,
)
from modules.growth_commentary import (
    commentary_section_map,
    derive_growth_snapshot,
    generate_rulebased_growth_commentary,
)
from modules.moat_analysis import MOAT_TYPES, analyze_moat
from modules.report_export import generate_html_report, grouped_metrics_tables, parse_memo_sections
from modules.scoring import (
    compute_all_scores,
    derive_final_category,
    derive_risk_level,
    overall_summary,
    score_label,
)
from modules.sentiment import classify_headline, score_headlines
from modules.ui_charts import plot_moat_radar, plot_score_rings, plot_valuation_bars
from modules.valuation_scenarios import (
    SCENARIO_WARNING,
    compute_scenario_table,
    default_scenarios,
    format_scenario_display,
)

DISCLAIMER = "Educational research assistant, not investment advice."

st.set_page_config(
    page_title="AI Indian Equity Tear Sheet Generator",
    layout="wide",
)

CUSTOM_CSS = """
<style>
    .block-container {
        max-width: 1100px;
        padding-top: 1.5rem;
        padding-bottom: 2rem;
    }
    .app-header h1 {
        font-size: 1.85rem;
        font-weight: 700;
        color: #0f2744;
        margin-bottom: 0.15rem;
    }
    .app-header .subtitle {
        font-size: 1rem;
        color: #5a6a7a;
        margin-bottom: 0.75rem;
    }
    .disclaimer-banner {
        background: #fff8e6;
        border: 1px solid #e6c200;
        border-radius: 8px;
        padding: 10px 14px;
        font-size: 0.88rem;
        color: #5c4a00;
        margin-bottom: 1.25rem;
    }
    .hero-card {
        background: linear-gradient(135deg, #0f2744 0%, #1a3d66 100%);
        color: #fff;
        border-radius: 12px;
        padding: 1.5rem 1.75rem;
        margin-bottom: 1.25rem;
        box-shadow: 0 4px 14px rgba(15, 39, 68, 0.18);
    }
    .hero-card h2 {
        margin: 0 0 0.25rem;
        font-size: 1.45rem;
        color: #fff;
    }
    .hero-meta {
        color: #b8cce0;
        font-size: 0.9rem;
        margin-bottom: 1rem;
    }
    .hero-stat {
        font-size: 0.78rem;
        text-transform: uppercase;
        letter-spacing: 0.04em;
        color: #8fafc8;
        margin-bottom: 0.15rem;
    }
    .hero-value {
        font-size: 1.15rem;
        font-weight: 600;
        color: #fff;
    }
    .score-card {
        background: #fff;
        border: 1px solid #dde3ea;
        border-radius: 10px;
        padding: 0.85rem 0.75rem;
        text-align: center;
        box-shadow: 0 1px 4px rgba(0,0,0,0.05);
        min-height: 88px;
    }
    .score-card .sc-name {
        font-size: 0.72rem;
        font-weight: 600;
        color: #5a6a7a;
        text-transform: uppercase;
        letter-spacing: 0.03em;
        margin-bottom: 0.35rem;
    }
    .score-card .sc-value {
        font-size: 1.35rem;
        font-weight: 700;
        color: #0f2744;
    }
    .score-card .sc-label {
        font-size: 0.78rem;
        margin-top: 0.2rem;
        font-weight: 600;
    }
    .label-strong { color: #1a7f4b; }
    .label-average { color: #b8860b; }
    .label-weak { color: #c0392b; }
    .label-watch { color: #7f8c8d; }
    .section-header {
        font-size: 1.15rem;
        font-weight: 700;
        color: #0f2744;
        margin: 1rem 0 0.5rem;
        padding-bottom: 0.35rem;
        border-bottom: 2px solid #e8ecf0;
    }
    .memo-container {
        background: #fff;
        border: 1px solid #dde3ea;
        border-radius: 10px;
        padding: 1.5rem 2rem;
        max-width: 780px;
        margin: 0 auto;
        box-shadow: 0 1px 4px rgba(0,0,0,0.05);
        line-height: 1.6;
    }
    .memo-container h2 {
        font-size: 1.05rem;
        color: #0f2744;
        margin-top: 1.25rem;
        margin-bottom: 0.5rem;
        border-bottom: 1px solid #e8ecf0;
        padding-bottom: 0.3rem;
    }
    .memo-container p, .memo-container li {
        font-size: 0.95rem;
        color: #2c3e50;
    }
    .rationale-line {
        font-size: 0.88rem;
        color: #5a6a7a;
        margin-bottom: 0.5rem;
        padding-left: 0.5rem;
        border-left: 3px solid #dde3ea;
    }
    div[data-testid="stDataFrame"] {
        border: 1px solid #dde3ea;
        border-radius: 8px;
        overflow: hidden;
    }
    .disclaimer-sticky {
        position: sticky;
        top: 0;
        z-index: 999;
        background: #fffdf5;
        border-bottom: 1px solid #e6c200;
        padding: 6px 12px;
        font-size: 0.78rem;
        color: #5c4a00;
        margin-bottom: 0.75rem;
    }
    .hero-wrap {
        padding: 2px;
        border-radius: 14px;
        background: linear-gradient(120deg, #0f2744, #1a6b7a, #0f2744);
        background-size: 200% 200%;
        animation: heroBorder 8s ease infinite;
        margin-bottom: 1.25rem;
    }
    @keyframes heroBorder {
        0% { background-position: 0% 50%; }
        50% { background-position: 100% 50%; }
        100% { background-position: 0% 50%; }
    }
    .hero-wrap .hero-card {
        margin-bottom: 0;
        border-radius: 12px;
    }
    .pill {
        display: inline-block;
        padding: 0.15rem 0.55rem;
        border-radius: 999px;
        font-size: 0.78rem;
        font-weight: 600;
        margin-left: 0.35rem;
        vertical-align: middle;
    }
    .pill-core { background: #1a5c3a; color: #fff; }
    .pill-satellite { background: #4682b4; color: #fff; }
    .pill-watchlist { background: #d4a017; color: #1a1a2e; }
    .pill-avoid { background: #b85450; color: #fff; }
    .growth-snap-card {
        background: #fff;
        border: 1px solid #dde3ea;
        border-radius: 10px;
        padding: 0.75rem;
        text-align: center;
        animation: fadeIn 0.7s ease forwards;
        opacity: 0;
    }
    .growth-snap-card .gs-label {
        font-size: 0.68rem;
        text-transform: uppercase;
        color: #5a6a7a;
        letter-spacing: 0.03em;
    }
    .growth-snap-card .gs-value {
        font-size: 0.95rem;
        font-weight: 700;
        color: #0f2744;
        margin-top: 0.25rem;
    }
    @keyframes fadeIn {
        from { opacity: 0; }
        to { opacity: 1; }
    }
    div[data-testid="stDownloadButton"] button {
        background-color: #0f2744 !important;
        color: #fff !important;
        font-size: 1rem !important;
        padding: 0.65rem 1.25rem !important;
        border: none !important;
    }
</style>
"""

st.markdown(CUSTOM_CSS, unsafe_allow_html=True)

# ---------------------------------------------------------------------------
# Cached fetch wrappers (TTL 1 hour)
# ---------------------------------------------------------------------------


@st.cache_data(ttl=3600, show_spinner=False)
def cached_snapshot(ticker: str):
    return fetch_snapshot(ticker)


@st.cache_data(ttl=3600, show_spinner=False)
def cached_financials(ticker: str):
    return fetch_financials(ticker)


@st.cache_data(ttl=3600, show_spinner=False)
def cached_news(company_name: str, limit: int = 5):
    return fetch_news(company_name, limit=limit)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def fmt_display(value, kind: str = "number") -> str:
    """Render None as 'Data not available'; format numbers sensibly."""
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
        return f"{value}"
    except (TypeError, ValueError):
        return "Data not available"


def compute_metrics(snapshot: dict, financials: dict) -> dict:
    """Run all calculations in pure Python."""
    price = snapshot.get("current_price")
    eps = snapshot.get("eps") or financials.get("eps_current")
    bvps = snapshot.get("book_value_per_share")

    tce = financials.get("total_capital_employed")
    if tce is None:
        assets = financials.get("total_assets_current")
        cliab = financials.get("current_liabilities_current")
        if assets is not None and cliab is not None and (assets - cliab) > 0:
            tce = assets - cliab

    return {
        "revenue_growth": calc.revenue_growth(
            financials.get("revenue_current"),
            financials.get("revenue_previous"),
        ),
        "profit_growth": calc.profit_growth(
            financials.get("net_profit_current"),
            financials.get("net_profit_previous"),
        ),
        "eps_growth": calc.eps_growth(
            financials.get("eps_current"),
            financials.get("eps_previous"),
        ),
        "operating_margin": calc.operating_margin(
            financials.get("operating_profit_current"),
            financials.get("revenue_current"),
        ),
        "net_margin": calc.net_margin(
            financials.get("net_profit_current"),
            financials.get("revenue_current"),
        ),
        "roe": calc.roe(
            financials.get("net_profit_current"),
            financials.get("shareholder_equity_current"),
        ),
        "roce": calc.roce(financials.get("ebit_current"), tce),
        "debt_equity": calc.debt_equity(
            financials.get("total_debt_current"),
            financials.get("shareholder_equity_current"),
        ),
        "interest_coverage": calc.interest_coverage(
            financials.get("ebit_current"),
            financials.get("interest_expense_current"),
        ),
        "free_cash_flow": calc.free_cash_flow(
            financials.get("cfo_current"),
            financials.get("capex_current"),
        ),
        "cfo_pat_ratio": calc.cfo_pat_ratio(
            financials.get("cfo_current"),
            financials.get("net_profit_current"),
        ),
        "pe_ratio": calc.pe_ratio(price, eps),
        "pb_ratio": calc.pb_ratio(price, bvps),
        "cfo": financials.get("cfo_current"),
        "cash_and_equivalents": financials.get("cash_and_equivalents"),
    }


def plot_scorecard(summary: list) -> go.Figure:
    names = [s["name"] for s in summary]
    scores = [s["score"] if s["score"] is not None else 0 for s in summary]
    colors = ["#2ecc71" if (s or 0) >= 7 else "#f39c12" if (s or 0) >= 5 else "#e74c3c" for s in scores]
    hover = [
        f"{s['name']}: {s['score'] if s['score'] is not None else 'N/A'}/10<br>{s['rationale']}"
        for s in summary
    ]

    fig = go.Figure(go.Bar(
        x=scores,
        y=names,
        orientation="h",
        marker_color=colors,
        text=[f"{s}/10" if s else "N/A" for s in scores],
        textposition="outside",
        hovertext=hover,
        hoverinfo="text",
    ))
    fig.update_layout(
        title="Component Scores (/10)",
        xaxis=dict(range=[0, 10.5], title="Score"),
        height=340,
        margin=dict(l=20, r=40, t=45, b=20),
        showlegend=False,
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
    )
    return fig


def label_css_class(label: str) -> str:
    return {
        "Strong": "label-strong",
        "Average": "label-average",
        "Weak": "label-weak",
        "Watch": "label-watch",
    }.get(label, "label-watch")


def render_score_cards(summary: list) -> None:
    cols = st.columns(6)
    for col, item in zip(cols, summary):
        sc = item["score"]
        lbl = score_label(sc)
        score_txt = f"{sc}/10" if sc is not None else "N/A"
        col.markdown(
            f'<div class="score-card">'
            f'<div class="sc-name">{item["name"]}</div>'
            f'<div class="sc-value">{score_txt}</div>'
            f'<div class="sc-label {label_css_class(lbl)}">{lbl}</div>'
            f"</div>",
            unsafe_allow_html=True,
        )


def category_pill_class(category: str) -> str:
    return {
        "Core": "pill-core",
        "Satellite": "pill-satellite",
        "Watchlist": "pill-watchlist",
        "Avoid": "pill-avoid",
    }.get(category, "pill-watchlist")


def render_hero_card(snapshot: dict, ticker: str, category: str, risk_level: str, risk_rationale: str) -> None:
    name = html_module.escape(snapshot.get("name") or "Data not available")
    sector = html_module.escape(snapshot.get("sector") or "Data not available")
    industry = html_module.escape(snapshot.get("industry") or "Data not available")
    price = html_module.escape(fmt_display(snapshot.get("current_price"), "price"))
    mcap = html_module.escape(fmt_display(snapshot.get("market_cap"), "market_cap"))
    ticker_esc = html_module.escape(ticker)
    category_esc = html_module.escape(category)
    risk_esc = html_module.escape(risk_level)
    pill = category_pill_class(category)

    st.markdown(
        f"""
        <div class="hero-wrap">
        <div class="hero-card">
            <h2>{name}</h2>
            <div class="hero-meta">{ticker_esc} &nbsp;·&nbsp; {sector} &nbsp;·&nbsp; {industry}</div>
            <div style="display:flex; flex-wrap:wrap; gap:2rem;">
                <div><div class="hero-stat">Current Price</div><div class="hero-value">{price}</div></div>
                <div><div class="hero-stat">Market Cap</div><div class="hero-value">{mcap}</div></div>
                <div><div class="hero-stat">Final Category</div><div class="hero-value"><span class="pill {pill}">{category_esc}</span></div></div>
                <div><div class="hero-stat">Risk Level</div><div class="hero-value">{risk_esc}</div></div>
            </div>
        </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    st.caption(f"Risk level rule: {risk_rationale}")


def render_grouped_metrics(metrics: dict, snapshot: dict) -> None:
    groups = grouped_metrics_tables(metrics, snapshot)
    for title, rows in groups.items():
        st.markdown(f'<div class="section-header">{title}</div>', unsafe_allow_html=True)
        df = pd.DataFrame(rows, columns=["Metric", "Value"])
        st.dataframe(df, use_container_width=True, hide_index=True)


def render_memo_html(memo: str) -> None:
    """Render memo in a readable, width-constrained container."""
    sections = parse_memo_sections(memo)
    skip = {"scorecard reference"}
    parts = ['<div class="memo-container">']
    for key, body in sections.items():
        if key in skip or not body.strip():
            continue
        title = html_module.escape(key.title())
        clean = html_module.escape(body.replace("**", "").replace("*", ""))
        parts.append(f"<h2>{title}</h2><p>{clean}</p>")
    parts.append("</div>")
    st.markdown("\n".join(parts), unsafe_allow_html=True)


def bullet_list_from_section(text: str) -> None:
    if not text or text == "Data not available":
        st.write("Data not available")
        return
    lines = [ln.lstrip("- ").strip() for ln in text.splitlines() if ln.strip()]
    if text.strip().startswith("-") or len(lines) > 1:
        for ln in lines:
            if ln:
                st.markdown(f"- {ln}")
    else:
        st.markdown(text.replace("**", ""))


def build_tear_sheet_data(ticker: str) -> dict:
    """Fetch, calculate, score, and synthesise all tear sheet content."""
    snapshot = cached_snapshot(ticker)
    if snapshot is None:
        return {"error": f"Could not retrieve data for {ticker}."}

    financials = cached_financials(ticker)
    headlines = cached_news(snapshot.get("name", ticker))
    metrics = compute_metrics(snapshot, financials)
    sentiment = score_headlines(headlines)
    scores = compute_all_scores(metrics, snapshot, sentiment)
    summary = overall_summary(scores)
    final_category = derive_final_category(scores)
    risk_level, risk_rationale = derive_risk_level(scores)
    annual_history = build_annual_history(ticker, financials, snapshot)
    moat = analyze_moat(metrics, snapshot, scores, sentiment)
    officers = extract_officers(snapshot)
    gov_checklist = governance_checklist(snapshot, headlines)
    governance_summary = build_governance_summary(snapshot, headlines, officers)

    current_eps = snapshot.get("eps") or financials.get("eps_current")
    current_pe = metrics.get("pe_ratio") or snapshot.get("trailing_pe")
    valuation = compute_scenario_table(
        current_eps,
        snapshot.get("current_price"),
        current_pe,
        years=3,
    )

    payload = {
        "snapshot": snapshot,
        "metrics": metrics,
        "scores": scores,
        "sentiment": sentiment,
        "headlines": headlines,
        "financials_meta": {"period_note": financials.get("period_note")},
    }

    memo_source = "rule-based"
    try:
        memo = generate_ai_memo(payload)
        memo_source = "ai"
    except GeminiSynthesisError:
        memo = generate_rulebased_memo(payload)

    growth_source = "rule-based"
    try:
        growth_commentary = generate_growth_commentary(payload, moat, valuation)
        growth_source = "ai"
    except GeminiSynthesisError:
        growth_commentary = generate_rulebased_growth_commentary(payload, moat, valuation)

    sentiment_summary = (
        f"{sentiment.get('positive_count', 0)} positive, "
        f"{sentiment.get('negative_count', 0)} negative, "
        f"{sentiment.get('neutral_count', 0)} neutral headlines"
    )

    return {
        "ticker": ticker,
        "snapshot": snapshot,
        "financials": financials,
        "headlines": headlines,
        "metrics": metrics,
        "sentiment": sentiment,
        "scores": scores,
        "summary": summary,
        "final_category": final_category,
        "risk_level": risk_level,
        "risk_rationale": risk_rationale,
        "annual_history": annual_history,
        "moat": moat,
        "officers": officers,
        "gov_checklist": gov_checklist,
        "governance_summary": governance_summary,
        "valuation": valuation,
        "current_eps": current_eps,
        "current_pe": current_pe,
        "payload": payload,
        "memo": memo,
        "memo_source": memo_source,
        "growth_commentary": growth_commentary,
        "growth_source": growth_source,
        "sentiment_summary": sentiment_summary,
        "memo_sections": parse_memo_sections(memo),
    }


def render_valuation_tab(ts: dict) -> dict:
    """Interactive scenario-based valuation; returns updated valuation dict."""
    st.markdown('<div class="section-header">Scenario-Based Valuation Range</div>', unsafe_allow_html=True)
    st.warning(SCENARIO_WARNING)

    current_eps = ts.get("current_eps")
    current_pe = ts.get("current_pe")
    price = ts["snapshot"].get("current_price")

    if current_eps is None or current_eps <= 0:
        st.info("EPS not available, valuation scenario cannot be calculated.")
        return ts["valuation"]

    defaults = default_scenarios(current_pe)
    years = st.number_input("Time horizon (years)", min_value=1, max_value=10, value=3, step=1)

    st.caption(f"Current EPS: ₹{current_eps:.2f} · Current P/E: {fmt_display(current_pe, 'times')} · Price: {fmt_display(price, 'price')}")

    custom = {}
    cols = st.columns(3)
    for col, case in zip(cols, ("Bear", "Base", "Bull")):
        with col:
            st.markdown(f"**{case} case**")
            custom[case] = {
                "growth_rate_pct": st.number_input(
                    f"{case} growth %",
                    value=float(defaults[case]["growth_rate_pct"]),
                    min_value=-50.0,
                    max_value=100.0,
                    step=0.5,
                    key=f"val_g_{case}_{ts['ticker']}",
                ),
                "exit_pe": st.number_input(
                    f"{case} exit P/E",
                    value=float(defaults[case]["exit_pe"]),
                    min_value=1.0,
                    max_value=100.0,
                    step=0.5,
                    key=f"val_pe_{case}_{ts['ticker']}",
                ),
            }

    valuation = compute_scenario_table(current_eps, price, current_pe, years=int(years), custom=custom)
    display_rows = [format_scenario_display(r) for r in valuation.get("scenarios", [])]
    if display_rows:
        st.dataframe(pd.DataFrame(display_rows), use_container_width=True, hide_index=True)
    fig = plot_valuation_bars(valuation, price)
    if fig:
        st.plotly_chart(fig, use_container_width=True)
        st.caption("Scenario-based range only. Not a price target.")
    else:
        st.caption("Chart unavailable — EPS data required.")
    return valuation


def render_growth_snapshot_cards(snapshot_cards: dict) -> None:
    labels = list(snapshot_cards.keys())
    cols = st.columns(6)
    for col, label in zip(cols, labels):
        val = html_module.escape(snapshot_cards.get(label, "Insufficient Data"))
        col.markdown(
            f'<div class="growth-snap-card" style="animation-delay:0.1s;">'
            f'<div class="gs-label">{html_module.escape(label)}</div>'
            f'<div class="gs-value">{val}</div></div>',
            unsafe_allow_html=True,
        )


def render_promoter_headlines(category_data: dict) -> None:
    """Render one promoter news category expander."""
    headlines = category_data.get("headlines", [])
    sent = category_data.get("sentiment", {})
    pos = sent.get("positive_count", 0)
    neg = sent.get("negative_count", 0)
    neu = sent.get("neutral_count", 0)
    st.caption(f"{pos} positive · {neg} negative · {neu} neutral")
    if not headlines:
        st.write("No headlines found for this category.")
        return
    for h in headlines:
        title = h.get("title", "")
        label = classify_headline(title)
        emoji = {"positive": "🟢", "negative": "🔴", "neutral": "⚪"}.get(label, "⚪")
        source = h.get("source") or "Unknown"
        published = h.get("published") or ""
        link = h.get("link", "#")
        st.markdown(f"{emoji} [{title}]({link}) — *{source}* · {published}")


# ---------------------------------------------------------------------------
# UI
# ---------------------------------------------------------------------------

st.markdown(
    """
    <div class="app-header">
        <h1>AI Indian Equity Tear Sheet Generator</h1>
        <div class="subtitle">Educational research assistant for Indian listed equities</div>
    </div>
    <div class="disclaimer-sticky">⚠️ Educational research assistant, not investment advice.</div>
    """,
    unsafe_allow_html=True,
)

col_input, col_btn = st.columns([3, 1])
with col_input:
    raw_ticker = st.text_input(
        "Ticker",
        value="TCS.NS",
        placeholder="e.g. TCS.NS, RELIANCE.NS, HDFCBANK.NS, 500325.BO",
        help="NSE (.NS), BSE (.BO), or bare symbol / BSE code",
        label_visibility="collapsed",
    )
with col_btn:
    st.write("")
    st.write("")
    generate = st.button("Generate Tear Sheet", type="primary", use_container_width=True)

if generate:
    ticker = normalise_ticker(raw_ticker)
    if not ticker:
        st.error("Please enter a valid ticker.")
        st.stop()
    with st.spinner(f"Building tear sheet for {ticker}..."):
        result = build_tear_sheet_data(ticker)
    if result.get("error"):
        st.error(result["error"])
        st.stop()
    st.session_state["tear_sheet"] = result

ts = st.session_state.get("tear_sheet")

if ts:
    ticker = ts["ticker"]
    snapshot = ts["snapshot"]
    financials = ts["financials"]
    headlines = ts["headlines"]
    metrics = ts["metrics"]
    sentiment = ts["sentiment"]
    scores = ts["scores"]
    summary = ts["summary"]
    final_category = ts["final_category"]
    risk_level = ts["risk_level"]
    risk_rationale = ts["risk_rationale"]
    annual_history = ts["annual_history"]
    moat = ts["moat"]
    officers = ts["officers"]
    gov_checklist = ts["gov_checklist"]
    governance_summary = ts["governance_summary"]
    memo = ts["memo"]
    memo_source = ts["memo_source"]
    growth_commentary = ts["growth_commentary"]
    growth_source = ts["growth_source"]
    sentiment_summary = ts["sentiment_summary"]
    memo_sections = ts["memo_sections"]

    company_data = {
        "ticker": ticker,
        "name": snapshot.get("name"),
        "sector": snapshot.get("sector"),
        "industry": snapshot.get("industry"),
        "current_price": snapshot.get("current_price"),
        "market_cap": snapshot.get("market_cap"),
        "final_category": final_category,
        "risk_level": risk_level,
        "sentiment_summary": sentiment_summary,
        "snapshot": snapshot,
    }

    render_hero_card(snapshot, ticker, final_category, risk_level, risk_rationale)
    render_score_cards(summary)

    (
        tab_overview,
        tab_annual,
        tab_metrics,
        tab_moat,
        tab_governance,
        tab_valuation,
        tab_news,
        tab_memo,
        tab_growth,
        tab_download,
        tab_debug,
    ) = st.tabs([
        "📊 Overview",
        "📅 Annual Financial History",
        "📐 Key Ratios",
        "🏰 Moat & Competitive Advantage",
        "👤 Promoter & Governance",
        "🎯 Valuation Scenarios",
        "📰 News & Sentiment",
        "🤖 AI Memo",
        "🚀 Future Growth & Scalability",
        "📥 Download Report",
        "🔧 Debug",
    ])

    with tab_overview:
        st.markdown('<div class="section-header">Company Snapshot</div>', unsafe_allow_html=True)
        snap_df = pd.DataFrame([
            ("Company", snapshot.get("name") or "Data not available"),
            ("Ticker", ticker),
            ("Sector", snapshot.get("sector") or "Data not available"),
            ("Industry", snapshot.get("industry") or "Data not available"),
            ("Current price", fmt_display(snapshot.get("current_price"), "price")),
            ("Market cap", fmt_display(snapshot.get("market_cap"), "market_cap")),
            ("52-week high", fmt_display(snapshot.get("fifty_two_week_high"), "price")),
            ("52-week low", fmt_display(snapshot.get("fifty_two_week_low"), "price")),
            ("P/E (trailing)", fmt_display(snapshot.get("trailing_pe"), "times")),
            ("P/B", fmt_display(snapshot.get("price_to_book"), "times")),
            ("Dividend yield", fmt_display(snapshot.get("dividend_yield"), "pct")),
        ], columns=["Field", "Value"])
        st.dataframe(snap_df, use_container_width=True, hide_index=True)

        st.markdown('<div class="section-header">Quick Verdict</div>', unsafe_allow_html=True)
        st.markdown(memo_sections.get("quick verdict", "Data not available").replace("**", ""))

        st.markdown('<div class="section-header">Final Category</div>', unsafe_allow_html=True)
        cat_body = memo_sections.get("final category", "")
        if cat_body:
            st.markdown(cat_body.replace("**", ""))
        else:
            st.markdown(f"**{final_category}** — Analytical research bucket, not a buy/sell call.")

        st.markdown('<div class="section-header">Key Risks</div>', unsafe_allow_html=True)
        bullet_list_from_section(memo_sections.get("key risks", ""))

        st.markdown('<div class="section-header">What Can Re-rate the Stock</div>', unsafe_allow_html=True)
        bullet_list_from_section(memo_sections.get("what can re-rate the stock", ""))

    with tab_annual:
        st.caption(annual_history.get("note", ""))
        df = annual_history.get("dataframe")
        if df is not None and not df.empty:
            styled = style_annual_history_table(
                df, annual_history.get("numeric_rows", {}), annual_history.get("years", [])
            )
            st.dataframe(styled, use_container_width=True)
            st.caption("Green = improving, Red = declining vs prior year.")
        else:
            st.info(annual_history.get("note", "Annual financial history not available."))

    with tab_metrics:
        period_note = financials.get("period_note", "annual")
        st.caption(f"Statement metrics from yfinance ({period_note} periods where available).")
        render_grouped_metrics(metrics, snapshot)

        st.markdown('<div class="section-header">Scorecard</div>', unsafe_allow_html=True)
        st.caption("Transparent rule-based scores — not investment recommendations.")
        ring_fig = plot_score_rings(summary)
        if ring_fig:
            st.plotly_chart(ring_fig, use_container_width=True)
        else:
            st.plotly_chart(plot_scorecard(summary), use_container_width=True)
        for item in summary:
            score_txt = f"{item['score']}/10" if item["score"] is not None else "N/A"
            st.markdown(
                f'<div class="rationale-line"><strong>{item["name"]}</strong> ({score_txt}): '
                f'{item["rationale"]}</div>',
                unsafe_allow_html=True,
            )

    with tab_moat:
        radar = plot_moat_radar(MOAT_TYPES, moat.get("radar_scores", {}))
        if radar:
            st.plotly_chart(radar, use_container_width=True)
        st.markdown(f"**Moat Strength:** {moat.get('strength')}")
        st.markdown(f"**Likely Moat Type:** {moat.get('likely_moat_type')}")
        st.markdown(moat.get("summary", "").replace("**", ""))
        st.markdown('<div class="section-header">Moat Type Assessment</div>', unsafe_allow_html=True)
        moat_df = pd.DataFrame([
            (t, moat.get("moat_type_notes", {}).get(t, "—")) for t in MOAT_TYPES
        ], columns=["Moat Type", "Assessment"])
        st.dataframe(moat_df, use_container_width=True, hide_index=True)
        st.markdown('<div class="section-header">Evidence from Financials</div>', unsafe_allow_html=True)
        for e in moat.get("evidence", []):
            st.markdown(f"- {e}")
        st.markdown('<div class="section-header">What Could Weaken the Moat</div>', unsafe_allow_html=True)
        for w in moat.get("weakeners", []):
            st.markdown(f"- {w}")

    with tab_governance:
        st.caption("Research helper — verify all governance items in primary sources (annual report, MCA, exchange filings).")
        if officers:
            st.markdown('<div class="section-header">Company Officers (yfinance)</div>', unsafe_allow_html=True)
            off_df = pd.DataFrame([
                (
                    o.get("name"),
                    o.get("title"),
                    o.get("age") if o.get("age") is not None else "Data not available",
                    o.get("year_born") if o.get("year_born") is not None else "Data not available",
                    o.get("total_pay") if o.get("total_pay") is not None else "Data not available",
                )
                for o in officers
            ], columns=["Name", "Title", "Age", "Year Born", "Total Pay"])
            st.dataframe(off_df, use_container_width=True, hide_index=True)
        else:
            st.info("Officer data not available from yfinance.")

        st.markdown('<div class="section-header">Manual Director / Promoter Search</div>', unsafe_allow_html=True)
        c1, c2 = st.columns(2)
        with c1:
            promo_name = st.text_input("Promoter / director name", key="gov_name")
        with c2:
            din_num = st.text_input("DIN (optional)", key="gov_din")
        links = build_research_links(snapshot.get("name", ticker), promo_name, din_num)
        for link in links:
            st.link_button(link["label"], link["url"], use_container_width=False)

        st.markdown('<div class="section-header">Promoter News & Reputation Research</div>', unsafe_allow_html=True)
        st.caption(
            "Research helper only. Headlines sourced from Google News RSS. "
            "Verify all findings independently before use."
        )
        promo_search = st.text_input(
            "Promoter / director name for news search",
            key="promo_news_name",
            placeholder="Enter name, then click Search",
        )
        if st.button("Search promoter news", key="promo_news_btn"):
            if promo_search.strip():
                with st.spinner("Fetching promoter headlines..."):
                    st.session_state["promoter_news"] = fetch_promoter_news_categories(
                        promo_search.strip(),
                        snapshot.get("name", ticker),
                    )
                    st.session_state["promoter_news_name"] = promo_search.strip()
            else:
                st.warning("Enter a promoter/director name first.")

        promoter_news = st.session_state.get("promoter_news")
        if promoter_news:
            legal_neg = False
            for cat_title, cat_data in promoter_news.items():
                with st.expander(cat_title, expanded=False):
                    render_promoter_headlines(cat_data)
                    if cat_title == "Legal / Regulatory Flags":
                        if cat_data.get("sentiment", {}).get("negative_count", 0) > 0:
                            legal_neg = True
            if legal_neg:
                st.warning(
                    "⚠️ Potential legal/regulatory headlines found — verify independently."
                )

        st.markdown('<div class="section-header">Governance Checklist</div>', unsafe_allow_html=True)
        st.dataframe(
            pd.DataFrame(gov_checklist)[["flag", "status", "note"]],
            use_container_width=True,
            hide_index=True,
        )

    with tab_valuation:
        valuation_live = render_valuation_tab(ts)
        ts["valuation"] = valuation_live

    with tab_news:
        st.caption("Keyword sentiment heuristic — not NLP. Treat as a rough signal only.")
        if headlines:
            label_map = {l["title"]: l["label"] for l in sentiment.get("labels", [])}
            for h in headlines:
                title = h.get("title", "")
                label = label_map.get(title, "neutral")
                emoji = {"positive": "🟢", "negative": "🔴", "neutral": "⚪"}.get(label, "⚪")
                link = h.get("link", "#")
                source = h.get("source") or "Unknown"
                published = h.get("published") or ""
                st.markdown(f"{emoji} **[{label.capitalize()}]** [{title}]({link}) — *{source}* · {published}")
            st.metric("Sentiment score (/10)", sentiment.get("sentiment_score") or "N/A")
        else:
            st.info("No recent headlines found.")

    with tab_memo:
        if memo_source == "ai":
            st.success("AI-synthesised explanation (Gemini)")
        else:
            st.info("Rule-based explanation (AI synthesis disabled)")
        render_memo_html(memo)

    with tab_growth:
        growth_snap = derive_growth_snapshot(
            metrics, scores, sentiment, snapshot, financials, annual_history
        )
        render_growth_snapshot_cards(growth_snap)
        st.divider()
        if growth_source == "ai":
            st.success("AI-synthesised growth commentary (Gemini)")
        else:
            st.info("Rule-based commentary (AI synthesis disabled)")
        sections = commentary_section_map(growth_commentary)
        for heading, body in sections.items():
            with st.expander(heading, expanded=False):
                text = (body or "Data not available — requires manual review.").replace("**", "")
                st.markdown(text)

    with tab_download:
        st.markdown('<div class="section-header">Download Tear Sheet Report</div>', unsafe_allow_html=True)
        st.caption("Self-contained HTML report. No news links or raw debug data.")
        v2 = {
            "annual_history": annual_history,
            "moat": moat,
            "governance_summary": governance_summary,
            "governance_checklist": gov_checklist,
            "valuation": ts.get("valuation", {}),
            "growth_commentary": growth_commentary,
        }
        html_report = generate_html_report(company_data, metrics, scores, memo, v2=v2)
        st.download_button(
            label="📄 Download Tear Sheet Report",
            data=html_report,
            file_name=f"{ticker.replace('.', '_')}_tear_sheet.html",
            mime="text/html",
            use_container_width=True,
        )
        st.caption(f"Report size: {len(html_report):,} bytes · News summary: {sentiment_summary}")

    with tab_debug:
        with st.expander("yfinance info dict", expanded=False):
            st.json(snapshot.get("raw_info", {}))
        with st.expander("Income statement", expanded=False):
            inc = financials.get("income_statement")
            st.dataframe(inc) if inc is not None and not inc.empty else st.write("Data not available")
        with st.expander("Balance sheet", expanded=False):
            bal = financials.get("balance_sheet")
            st.dataframe(bal) if bal is not None and not bal.empty else st.write("Data not available")
        with st.expander("Cash flow statement", expanded=False):
            cf = financials.get("cash_flow")
            st.dataframe(cf) if cf is not None and not cf.empty else st.write("Data not available")
        with st.expander("News headlines (raw)", expanded=False):
            st.json(headlines) if headlines else st.write("Data not available")
        with st.expander("Computed metrics, scores & V2 modules", expanded=False):
            st.json({
                "metrics": metrics,
                "scores": scores,
                "sentiment": sentiment,
                "annual_history_note": annual_history.get("note"),
                "moat_strength": moat.get("strength"),
            })

elif not generate:
    st.info("Enter a ticker above and click **Generate Tear Sheet** to begin.")

st.markdown(
    f'<p style="text-align:center; color:#7a8794; font-size:0.8rem; margin-top:1.5rem;">{DISCLAIMER}</p>',
    unsafe_allow_html=True,
)
