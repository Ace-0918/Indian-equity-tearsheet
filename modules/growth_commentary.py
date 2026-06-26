"""
Future growth & scalability commentary — rule-based fallback.

Gemini synthesis lives in modules.ai_synthesis.generate_growth_commentary.
"""

from __future__ import annotations

from typing import Any, Dict

DISCLAIMER = "Educational research assistant, not investment advice."
LABEL = "**Rule-based commentary (AI synthesis disabled).**"

SECTIONS = [
    "Is the company scalable?",
    "Asset-light vs capital-intensive growth",
    "Room for margin expansion",
    "Possible growth drivers",
    "What could slow growth",
    "News and sector sentiment impact",
    "What would make the stock re-rate",
    "What would weaken the thesis",
]


def _fmt_pct(v):
    if v is None:
        return "Data not available"
    return f"{v:.1f}%"


def _scalability_text(metrics: dict, snapshot: dict) -> str:
    rg = metrics.get("revenue_growth")
    pg = metrics.get("profit_growth")
    roe = metrics.get("roe")
    if rg is not None and rg > 10 and pg is not None and pg > 0:
        return (
            f"Revenue growth of {_fmt_pct(rg)} with positive profit growth suggests "
            "the business model has scaled recently. Confirm sustainability in annual reports."
        )
    if rg is not None and rg > 0:
        return (
            f"Modest revenue growth ({_fmt_pct(rg)}) indicates some scalability, "
            "but momentum is not strong on available data."
        )
    return (
        "Growth rates are weak or unavailable on yfinance — scalability cannot be "
        "confirmed from public data alone. Review segment disclosures manually."
    )


def _capital_intensity_text(metrics: dict) -> str:
    de = metrics.get("debt_equity")
    capex_signal = metrics.get("free_cash_flow")
    cfo_pat = metrics.get("cfo_pat_ratio")
    if de is not None and de > 1.0:
        return (
            f"D/E of {de:.2f} and leverage metrics suggest a more capital-intensive "
            "profile. Growth may require balance-sheet capacity."
        )
    if capex_signal is not None and capex_signal > 0 and cfo_pat is not None and cfo_pat >= 1.0:
        return (
            "Positive free cash flow with healthy CFO/PAT suggests relatively efficient "
            "cash conversion — growth appears less capital-hungry on available data."
        )
    return (
        "Capital intensity is unclear from partial data — inspect capex/revenue and "
        "working-capital trends in annual reports."
    )


def _margin_expansion_text(metrics: dict) -> str:
    opm = metrics.get("operating_margin")
    npm = metrics.get("net_margin")
    if opm is not None and opm >= 15:
        return (
            f"Operating margin already at {_fmt_pct(opm)} — expansion may be limited "
            "unless mix improves or costs are cut. Further upside needs operating leverage proof."
        )
    if opm is not None and opm >= 8:
        return (
            f"Operating margin at {_fmt_pct(opm)} leaves room for modest expansion if "
            "scale benefits materialise."
        )
    return "Margin data limited or low — margin expansion thesis requires manual cost/mix analysis."


def _growth_drivers(metrics: dict, scores: dict, moat: dict) -> str:
    drivers = []
    if scores.get("growth", {}).get("score") is not None and scores["growth"]["score"] >= 7:
        drivers.append("Historical revenue/earnings growth scores above threshold")
    if moat.get("strength") in ("Strong", "Moderate"):
        drivers.append(f"Competitive positioning ({moat.get('likely_moat_type')}) may support share gains")
    if metrics.get("revenue_growth") is not None and metrics["revenue_growth"] > 10:
        drivers.append("Double-digit revenue growth on reported figures")
    if not drivers:
        drivers.append("Sector tailwinds and execution on stated strategy (verify in annual report)")
    return "\n".join(f"- {d}" for d in drivers)


def _growth_slowers(metrics: dict, sentiment: dict) -> str:
    items = []
    if metrics.get("profit_growth") is not None and metrics["profit_growth"] < 0:
        items.append("Declining earnings on latest comparison period")
    if metrics.get("debt_equity") is not None and metrics["debt_equity"] > 1.0:
        items.append("Elevated leverage may constrain investment")
    if sentiment.get("negative_count", 0) > sentiment.get("positive_count", 0):
        items.append("Recent negative-leaning news sentiment (keyword scan)")
    if not items:
        items.append("Macro slowdown, competition, and execution missteps (standard risks)")
    return "\n".join(f"- {i}" for i in items)


def _news_impact(sentiment: dict, snapshot: dict) -> str:
    score = sentiment.get("sentiment_score")
    sector = snapshot.get("sector") or "Data not available"
    if score is None:
        return (
            f"No recent headlines retrieved. Sector context ({sector}) should be "
            "assessed separately via industry reports."
        )
    tone = "neutral-to-positive" if score >= 6 else "neutral" if score >= 4 else "negative-leaning"
    return (
        f"Keyword sentiment scores {score}/10 ({tone}). This is a rough headline scan, "
        f"not NLP. Combined with {sector} sector dynamics, treat news as a secondary signal."
    )


def _rerate_text(scores: dict, valuation: dict) -> str:
    items = []
    if scores.get("valuation", {}).get("score") is not None and scores["valuation"]["score"] >= 7:
        items.append("Valuation comfort score suggests multiples are not stretched vs rules used")
    if valuation.get("computable"):
        bull = next((s for s in valuation.get("scenarios", []) if s.get("case") == "Bull"), None)
        if bull and bull.get("upside_downside_pct") is not None and bull["upside_downside_pct"] > 0:
            items.append("Bull scenario implies upside vs current price on stated assumptions")
    items.append("Sustained earnings upgrades and sector re-rating")
    return "\n".join(f"- {i}" for i in items)


def _weaken_text(metrics: dict, moat: dict) -> str:
    items = list(moat.get("weakeners", []))[:3]
    if metrics.get("cfo_pat_ratio") is not None and metrics["cfo_pat_ratio"] < 0.7:
        items.append("Weak cash conversion (CFO/PAT below 0.7)")
    if not items:
        items.append("Growth deceleration, margin compression, or governance concerns")
    return "\n".join(f"- {i}" for i in items)


def generate_rulebased_growth_commentary(
    payload: dict,
    moat: dict,
    valuation: dict,
) -> str:
    """Deterministic growth/scalability commentary with all required sections."""
    metrics = payload.get("metrics") or {}
    scores = payload.get("scores") or {}
    snapshot = payload.get("snapshot") or {}
    sentiment = payload.get("sentiment") or {}

    body = {
        "Is the company scalable?": _scalability_text(metrics, snapshot),
        "Asset-light vs capital-intensive growth": _capital_intensity_text(metrics),
        "Room for margin expansion": _margin_expansion_text(metrics),
        "Possible growth drivers": _growth_drivers(metrics, scores, moat),
        "What could slow growth": _growth_slowers(metrics, sentiment),
        "News and sector sentiment impact": _news_impact(sentiment, snapshot),
        "What would make the stock re-rate": _rerate_text(scores, valuation),
        "What would weaken the thesis": _weaken_text(metrics, moat),
    }

    parts = [LABEL, "", f"*{DISCLAIMER}*", ""]
    for heading in SECTIONS:
        parts.append(f"## {heading}")
        parts.append(body.get(heading, "Data not available — requires manual review."))
        parts.append("")

    parts.append(f"*{DISCLAIMER}*")
    return "\n".join(parts)


def derive_growth_snapshot(
    metrics: dict,
    scores: dict,
    sentiment: dict,
    snapshot: dict,
    financials: dict,
    annual_history: dict,
) -> Dict[str, str]:
    """
    Six snapshot cards derived only from metrics and scores already computed.
    """
    rev = financials.get("revenue_current")
    capex = financials.get("capex_current")
    sector = (snapshot.get("sector") or "").lower()
    industry = (snapshot.get("industry") or "").lower()

    if rev and rev > 0 and capex is not None:
        ratio = abs(capex) / rev
        if ratio < 0.08:
            scalability = "Asset-Light"
        elif ratio > 0.25:
            scalability = "Asset-Heavy"
        else:
            scalability = "Mixed"
    elif any(k in f"{sector} {industry}" for k in ("software", "it services", "bank")):
        scalability = "Mixed"
    else:
        scalability = "Insufficient Data"

    rg = metrics.get("revenue_growth")
    pg = metrics.get("profit_growth")
    if rg is not None and pg is not None:
        if rg > 10 and pg > 5:
            growth_trend = "Strong"
        elif rg > 0 and pg >= 0:
            growth_trend = "Moderate"
        elif rg < 0 or pg < 0:
            growth_trend = "Declining"
        else:
            growth_trend = "Weak"
    elif rg is not None:
        growth_trend = "Moderate" if rg > 0 else "Weak"
    else:
        growth_trend = "Insufficient Data"

    margin_nums = (annual_history.get("numeric_rows") or {}).get("Operating Margin", [])
    margin_nums = [m for m in margin_nums if m is not None]
    if len(margin_nums) >= 2:
        diff = margin_nums[0] - margin_nums[1]
        if diff > 0.5:
            margin_dir = "Expanding"
        elif diff < -0.5:
            margin_dir = "Compressing"
        else:
            margin_dir = "Stable"
    elif metrics.get("operating_margin") is not None:
        margin_dir = "Stable"
    else:
        margin_dir = "Insufficient Data"

    fcf = metrics.get("free_cash_flow")
    if fcf is None:
        fcf_quality = "Insufficient Data"
    elif fcf > 0:
        fcf_quality = "Positive"
    else:
        fcf_quality = "Negative"

    g_score = scores.get("growth", {}).get("score")
    v_score = scores.get("valuation", {}).get("score")
    if g_score is not None and v_score is not None:
        avg = (g_score + v_score) / 2
        if avg >= 7:
            rerate = "High"
        elif avg >= 5.5:
            rerate = "Moderate"
        else:
            rerate = "Low"
    else:
        rerate = "Insufficient Data"

    sent = sentiment.get("sentiment_score")
    if sent is None:
        news_tail = "Insufficient Data"
    elif sent >= 6:
        news_tail = "Positive"
    elif sent >= 4:
        news_tail = "Neutral"
    else:
        news_tail = "Negative"

    return {
        "Scalability Type": scalability,
        "Growth Trend": growth_trend,
        "Margin Direction": margin_dir,
        "FCF Quality": fcf_quality,
        "Re-rating Potential": rerate,
        "News Tailwind": news_tail,
    }


def commentary_section_map(commentary: str) -> Dict[str, str]:
    """Map growth commentary markdown to section bodies for expanders."""
    from modules.report_export import parse_memo_sections

    sections = parse_memo_sections(commentary)
    mapping = {
        "Is the company scalable?": sections.get("is the company scalable?", ""),
        "Is growth asset-light or capital-intensive?": sections.get(
            "asset-light vs capital-intensive growth",
            sections.get("is growth asset-light or capital-intensive?", ""),
        ),
        "Is there room for margin expansion?": sections.get("room for margin expansion", ""),
        "What are the possible growth drivers?": sections.get("possible growth drivers", ""),
        "What could slow growth?": sections.get("what could slow growth", ""),
        "What impact could recent news or sector sentiment have?": sections.get(
            "news and sector sentiment impact",
            sections.get("what impact could recent news/sector sentiment have?", ""),
        ),
        "What would make the stock re-rate?": sections.get("what would make the stock re-rate", ""),
        "What would weaken the thesis?": sections.get("what would weaken the thesis", ""),
    }
    return mapping
