"""
Deterministic tear-sheet memo generator (fallback when Gemini is unavailable).

Produces the same section headings as the AI memo for a consistent UI.
"""

from __future__ import annotations

from typing import Any, Dict, Optional


DISCLAIMER = (
    "Educational research assistant, not investment advice. "
    "This memo is generated from limited public data using transparent rules."
)

RULE_BASED_LABEL = "**Rule-based explanation (AI synthesis disabled).**"


def _fmt(value, suffix: str = "", pct: bool = False) -> str:
    if value is None:
        return "Data not available"
    if pct:
        return f"{value:.1f}%"
    if isinstance(value, float):
        if abs(value) >= 1_000_000:
            return f"{value:,.0f}{suffix}"
        return f"{value:.2f}{suffix}"
    return f"{value}{suffix}"


def _score_line(name: str, entry: dict) -> str:
    score = entry.get("score")
    rationale = entry.get("rationale", "Insufficient data")
    if score is None:
        return f"- **{name}:** Data not available — {rationale}"
    return f"- **{name}:** {score}/10 — {rationale}"


def _derive_category(scores: dict) -> str:
    """Analytical bucket — not a buy/sell call."""
    numeric = [
        scores.get(k, {}).get("score")
        for k in ("growth", "profitability", "balance_sheet", "cash_flow", "valuation")
    ]
    available = [s for s in numeric if s is not None]
    if not available:
        return "Watchlist"

    avg = sum(available) / len(available)
    weak_count = sum(1 for s in available if s < 5.0)

    if avg >= 7.5 and weak_count == 0:
        return "Core"
    if avg >= 6.0 and weak_count <= 1:
        return "Satellite"
    if avg < 4.5 or weak_count >= 3:
        return "Avoid"
    return "Watchlist"


def generate_rulebased_memo(payload: dict) -> str:
    """
    Build a structured analyst memo from pre-computed metrics, scores, and headlines.

    payload keys: snapshot, metrics, scores, sentiment, headlines
    """
    snapshot = payload.get("snapshot") or {}
    metrics = payload.get("metrics") or {}
    scores = payload.get("scores") or {}
    sentiment = payload.get("sentiment") or {}
    headlines = payload.get("headlines") or []

    name = snapshot.get("name") or snapshot.get("ticker") or "the company"
    sector = snapshot.get("sector") or "Data not available"
    industry = snapshot.get("industry") or "Data not available"
    description = snapshot.get("description") or ""

    category = _derive_category(scores)

    growth_r = scores.get("growth", {}).get("rationale", "")
    prof_r = scores.get("profitability", {}).get("rationale", "")
    bs_r = scores.get("balance_sheet", {}).get("rationale", "")
    cf_r = scores.get("cash_flow", {}).get("rationale", "")
    val_r = scores.get("valuation", {}).get("rationale", "")
    news_r = scores.get("news_sentiment", {}).get("rationale", "")

    verdict_parts = []
    for key, label in [
        ("growth", "Growth"),
        ("profitability", "Profitability"),
        ("balance_sheet", "Balance sheet"),
        ("cash_flow", "Cash flow"),
        ("valuation", "Valuation"),
    ]:
        s = scores.get(key, {}).get("score")
        if s is not None:
            band = "strong" if s >= 7.5 else "moderate" if s >= 5.5 else "weak"
            verdict_parts.append(f"{label.lower()} appears {band} ({s}/10)")

    if not verdict_parts:
        quick_verdict = (
            f"{name} has limited publicly available fundamental data on yfinance. "
            "Further primary-source review is needed before forming a view."
        )
    else:
        quick_verdict = (
            f"Based on available public data, {name} shows: "
            + "; ".join(verdict_parts)
            + ". This is an analytical summary only — not a recommendation."
        )

    what_company_does = description[:600] + ("..." if len(description) > 600 else "") if description else (
        f"{name} operates in the {industry} industry ({sector} sector). "
        "Detailed business description was not available from the data source."
    )

    growth_text = (
        f"Revenue growth: {_fmt(metrics.get('revenue_growth'), pct=True)}; "
        f"net profit growth: {_fmt(metrics.get('profit_growth'), pct=True)}; "
        f"EPS growth: {_fmt(metrics.get('eps_growth'), pct=True)}. "
        f"Scoring rationale: {growth_r}"
    )

    profitability_text = (
        f"Operating margin: {_fmt(metrics.get('operating_margin'), pct=True)}; "
        f"net margin: {_fmt(metrics.get('net_margin'), pct=True)}; "
        f"ROE: {_fmt(metrics.get('roe'), pct=True)}; "
        f"ROCE: {_fmt(metrics.get('roce'), pct=True)}. "
        f"Scoring rationale: {prof_r}"
    )

    balance_text = (
        f"Debt/equity: {_fmt(metrics.get('debt_equity'))}; "
        f"interest coverage: {_fmt(metrics.get('interest_coverage'), suffix='×')}. "
        f"Scoring rationale: {bs_r}"
    )

    cashflow_text = (
        f"CFO: {_fmt(metrics.get('cfo'))}; "
        f"free cash flow: {_fmt(metrics.get('free_cash_flow'))}; "
        f"CFO/PAT: {_fmt(metrics.get('cfo_pat_ratio'))}. "
        f"Scoring rationale: {cf_r}"
    )

    valuation_text = (
        f"P/E: {_fmt(metrics.get('pe_ratio'), suffix='×')}; "
        f"P/B: {_fmt(metrics.get('pb_ratio'), suffix='×')}; "
        f"EV/EBITDA: {_fmt(snapshot.get('ev_ebitda'), suffix='×')}. "
        f"Scoring rationale: {val_r}"
    )

    if headlines:
        headline_lines = []
        labels = sentiment.get("labels") or []
        label_map = {l["title"]: l["label"] for l in labels}
        for h in headlines[:5]:
            title = h.get("title", "")
            label = label_map.get(title, "neutral")
            headline_lines.append(f"- [{label}] {title}")
        news_text = (
            "Recent headlines (keyword sentiment — not NLP):\n"
            + "\n".join(headline_lines)
            + f"\n\nScoring rationale: {news_r}"
        )
    else:
        news_text = f"No recent headlines retrieved. Scoring rationale: {news_r}"

    risks = []
    if metrics.get("debt_equity") is not None and metrics["debt_equity"] > 1.0:
        risks.append("Elevated leverage (D/E above 1.0)")
    if metrics.get("cfo_pat_ratio") is not None and metrics["cfo_pat_ratio"] < 0.7:
        risks.append("Weak cash conversion (CFO/PAT below 0.7)")
    if metrics.get("profit_growth") is not None and metrics["profit_growth"] < 0:
        risks.append("Declining earnings trajectory")
    if sentiment.get("negative_count", 0) > sentiment.get("positive_count", 0):
        risks.append("Recent news flow skews negative on keyword scan")
    if not risks:
        risks.append("Standard execution, regulatory, and macro risks for Indian equities")
    risks_text = "\n".join(f"- {r}" for r in risks)

    rerate = []
    if scores.get("growth", {}).get("score") is not None and scores["growth"]["score"] >= 7:
        rerate.append("Sustained revenue and earnings acceleration vs expectations")
    if scores.get("valuation", {}).get("score") is not None and scores["valuation"]["score"] >= 7:
        rerate.append("Valuation re-rating if market gains comfort on multiples")
    if scores.get("cash_flow", {}).get("score") is not None and scores["cash_flow"]["score"] >= 7:
        rerate.append("Improved free cash flow generation and capital allocation")
    rerate.append("Sector tailwinds or market-share gains visible in reported results")
    rerate_text = "\n".join(f"- {r}" for r in rerate)

    scorecard = "\n".join([
        _score_line("Growth", scores.get("growth", {})),
        _score_line("Profitability", scores.get("profitability", {})),
        _score_line("Balance Sheet", scores.get("balance_sheet", {})),
        _score_line("Cash Flow Quality", scores.get("cash_flow", {})),
        _score_line("Valuation Comfort", scores.get("valuation", {})),
        _score_line("News Sentiment", scores.get("news_sentiment", {})),
    ])

    memo = f"""{RULE_BASED_LABEL}

*{DISCLAIMER}*

---

## Quick verdict
{quick_verdict}

## What the company does
{what_company_does}

## Growth interpretation
{growth_text}

## Profitability interpretation
{profitability_text}

## Balance sheet interpretation
{balance_text}

## Cash flow interpretation
{cashflow_text}

## Valuation interpretation
{valuation_text}

## News/sentiment interpretation
{news_text}

## Key risks
{risks_text}

## What can re-rate the stock
{rerate_text}

## Final category
**{category}** — This is an analytical research bucket (Core / Satellite / Watchlist / Avoid), **not** a buy/sell call or price target. Portfolio fit depends on mandate, horizon, and risk tolerance.

---

### Scorecard reference
{scorecard}

---
*{DISCLAIMER}*
"""
    return memo
