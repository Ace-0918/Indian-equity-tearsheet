"""
Transparent, rule-based component scores out of 10.

All thresholds are defined as constants for auditability.
"""

from __future__ import annotations

from typing import Any, Dict, Optional, Tuple

# ---------------------------------------------------------------------------
# Growth thresholds (percent)
# ---------------------------------------------------------------------------
GROWTH_EXCELLENT = 20.0
GROWTH_GOOD = 10.0
GROWTH_MODEST = 0.0

# ---------------------------------------------------------------------------
# Profitability thresholds (percent)
# ---------------------------------------------------------------------------
ROE_STRONG = 18.0
ROE_MODERATE = 12.0
ROCE_STRONG = 15.0
ROCE_MODERATE = 10.0
OPM_STRONG = 15.0
OPM_MODERATE = 8.0
NPM_STRONG = 10.0
NPM_MODERATE = 5.0

# ---------------------------------------------------------------------------
# Balance sheet thresholds
# ---------------------------------------------------------------------------
DE_STRONG = 0.5
DE_MODERATE = 1.0
INTEREST_COVERAGE_COMFORTABLE = 5.0
INTEREST_COVERAGE_ADEQUATE = 2.5

# Sectors where D/E is not meaningful
FINANCIAL_SECTOR_KEYWORDS = (
    "financial",
    "bank",
    "insurance",
    "capital markets",
)

# ---------------------------------------------------------------------------
# Cash flow thresholds
# ---------------------------------------------------------------------------
CFO_PAT_STRONG = 1.0
CFO_PAT_MODERATE = 0.7

# ---------------------------------------------------------------------------
# Valuation absolute fallback bands
# ---------------------------------------------------------------------------
PE_LOW = 15.0
PE_MODERATE = 25.0
PE_HIGH = 40.0
PB_LOW = 2.0
PB_MODERATE = 4.0
PB_HIGH = 8.0

# Historical relative bands (current vs own average)
VALUATION_DISCOUNT = 0.85
VALUATION_PREMIUM = 1.15


def _band_score(value: Optional[float], bands: list) -> Optional[float]:
    """Map value through (threshold, score) pairs descending by threshold."""
    if value is None:
        return None
    for threshold, score in bands:
        if value >= threshold:
            return score
    return bands[-1][1] if bands else None


def _avg_available(values: list) -> Optional[float]:
    nums = [v for v in values if v is not None]
    if not nums:
        return None
    return sum(nums) / len(nums)


def _is_financial_sector(sector: Optional[str], industry: Optional[str]) -> bool:
    text = f"{sector or ''} {industry or ''}".lower()
    return any(kw in text for kw in FINANCIAL_SECTOR_KEYWORDS)


def score_growth(metrics: dict) -> Tuple[Optional[float], str]:
    """Score growth from revenue, profit, and EPS growth metrics."""
    rev = metrics.get("revenue_growth")
    profit = metrics.get("profit_growth")
    eps = metrics.get("eps_growth")

    parts = []
    missing = []
    sub_scores = []

    for name, val in [("Revenue growth", rev), ("Profit growth", profit), ("EPS growth", eps)]:
        if val is None:
            missing.append(name)
            continue
        if val >= GROWTH_EXCELLENT:
            sub_scores.append(9.0)
            parts.append(f"{name} {val:.1f}% → excellent")
        elif val >= GROWTH_GOOD:
            sub_scores.append(7.0)
            parts.append(f"{name} {val:.1f}% → good")
        elif val >= GROWTH_MODEST:
            sub_scores.append(5.0)
            parts.append(f"{name} {val:.1f}% → modest")
        else:
            sub_scores.append(3.0)
            parts.append(f"{name} {val:.1f}% → weak")

    if not sub_scores:
        return None, "Insufficient data"

    score = round(_avg_available(sub_scores), 1)
    rationale = "; ".join(parts)
    if missing:
        rationale += f" (missing: {', '.join(missing)})"
    return score, rationale


def score_profitability(metrics: dict) -> Tuple[Optional[float], str]:
    """Score profitability from ROE, ROCE, OPM, and NPM."""
    roe = metrics.get("roe")
    roce = metrics.get("roce")
    opm = metrics.get("operating_margin")
    npm = metrics.get("net_margin")

    parts = []
    missing = []
    sub_scores = []

    def _margin_score(val, strong, moderate, label):
        if val is None:
            missing.append(label)
            return
        if val >= strong:
            sub_scores.append(9.0)
            parts.append(f"{label} {val:.1f}% → strong")
        elif val >= moderate:
            sub_scores.append(6.5)
            parts.append(f"{label} {val:.1f}% → moderate")
        else:
            sub_scores.append(4.0)
            parts.append(f"{label} {val:.1f}% → below typical")

    _margin_score(roe, ROE_STRONG, ROE_MODERATE, "ROE")
    _margin_score(roce, ROCE_STRONG, ROCE_MODERATE, "ROCE")
    _margin_score(opm, OPM_STRONG, OPM_MODERATE, "OPM")
    _margin_score(npm, NPM_STRONG, NPM_MODERATE, "NPM")

    if not sub_scores:
        return None, "Insufficient data"

    score = round(_avg_available(sub_scores), 1)
    rationale = "; ".join(parts)
    if missing:
        rationale += f" (missing: {', '.join(missing)})"
    return score, rationale


def score_balance_sheet(metrics: dict, sector: Optional[str] = None, industry: Optional[str] = None) -> Tuple[Optional[float], str]:
    """Score balance sheet strength from D/E and interest coverage."""
    de = metrics.get("debt_equity")
    ic = metrics.get("interest_coverage")

    if _is_financial_sector(sector, industry):
        if ic is None:
            return 5.0, "Financial sector — D/E not meaningful; interest coverage unavailable"
        if ic >= INTEREST_COVERAGE_COMFORTABLE:
            return 7.5, f"Financial sector — D/E skipped; interest coverage {ic:.1f}× comfortable"
        if ic >= INTEREST_COVERAGE_ADEQUATE:
            return 6.0, f"Financial sector — D/E skipped; interest coverage {ic:.1f}× adequate"
        return 4.0, f"Financial sector — D/E skipped; interest coverage {ic:.1f}× thin"

    parts = []
    missing = []
    sub_scores = []

    if de is not None:
        if de < DE_STRONG:
            sub_scores.append(9.0)
            parts.append(f"D/E {de:.2f} → strong")
        elif de <= DE_MODERATE:
            sub_scores.append(6.5)
            parts.append(f"D/E {de:.2f} → moderate")
        else:
            sub_scores.append(3.5)
            parts.append(f"D/E {de:.2f} → stretched")
    else:
        missing.append("D/E")

    if ic is not None:
        if ic >= INTEREST_COVERAGE_COMFORTABLE:
            sub_scores.append(8.5)
            parts.append(f"Interest coverage {ic:.1f}× → comfortable")
        elif ic >= INTEREST_COVERAGE_ADEQUATE:
            sub_scores.append(6.0)
            parts.append(f"Interest coverage {ic:.1f}× → adequate")
        else:
            sub_scores.append(3.5)
            parts.append(f"Interest coverage {ic:.1f}× → thin")
    else:
        missing.append("interest coverage")

    if not sub_scores:
        return None, "Insufficient data"

    score = round(_avg_available(sub_scores), 1)
    rationale = "; ".join(parts)
    if missing:
        rationale += f" (missing: {', '.join(missing)})"
    return score, rationale


def score_cash_flow(metrics: dict) -> Tuple[Optional[float], str]:
    """Score cash flow quality from CFO/PAT and FCF."""
    cfo_pat = metrics.get("cfo_pat_ratio")
    fcf = metrics.get("free_cash_flow")

    parts = []
    missing = []
    sub_scores = []

    if cfo_pat is not None:
        if cfo_pat >= CFO_PAT_STRONG:
            sub_scores.append(8.5)
            parts.append(f"CFO/PAT {cfo_pat:.2f} → healthy")
        elif cfo_pat >= CFO_PAT_MODERATE:
            sub_scores.append(6.0)
            parts.append(f"CFO/PAT {cfo_pat:.2f} → moderate")
        else:
            sub_scores.append(3.5)
            parts.append(f"CFO/PAT {cfo_pat:.2f} → earnings quality concern")
    else:
        missing.append("CFO/PAT")

    if fcf is not None:
        if fcf > 0:
            sub_scores.append(8.0)
            parts.append("FCF positive")
        else:
            sub_scores.append(4.0)
            parts.append("FCF negative")
    else:
        missing.append("FCF")

    if not sub_scores:
        return None, "Insufficient data"

    score = round(_avg_available(sub_scores), 1)
    rationale = "; ".join(parts)
    if missing:
        rationale += f" (missing: {', '.join(missing)})"
    return score, rationale


def score_valuation(metrics: dict, snapshot: dict) -> Tuple[Optional[float], str]:
    """
    Valuation comfort score — lower relative valuation scores higher.

    Uses historical P/E and P/B averages when available; otherwise absolute bands.
    """
    pe = metrics.get("pe_ratio") or snapshot.get("trailing_pe")
    pb = metrics.get("pb_ratio") or snapshot.get("price_to_book")
    pe_avg = snapshot.get("pe_avg_history")
    pb_avg = snapshot.get("pb_avg_history")

    parts = []
    missing = []
    sub_scores = []
    used_history = False

    if pe is not None:
        if pe_avg is not None and pe_avg > 0:
            used_history = True
            ratio = pe / pe_avg
            if ratio <= VALUATION_DISCOUNT:
                sub_scores.append(8.5)
                parts.append(f"P/E {pe:.1f}× below own avg {pe_avg:.1f}×")
            elif ratio <= VALUATION_PREMIUM:
                sub_scores.append(6.0)
                parts.append(f"P/E {pe:.1f}× near own avg {pe_avg:.1f}×")
            else:
                sub_scores.append(4.0)
                parts.append(f"P/E {pe:.1f}× above own avg {pe_avg:.1f}×")
        else:
            if pe <= PE_LOW:
                sub_scores.append(8.5)
                parts.append(f"P/E {pe:.1f}× → relatively low (absolute band)")
            elif pe <= PE_MODERATE:
                sub_scores.append(6.5)
                parts.append(f"P/E {pe:.1f}× → moderate (absolute band)")
            elif pe <= PE_HIGH:
                sub_scores.append(5.0)
                parts.append(f"P/E {pe:.1f}× → elevated (absolute band)")
            else:
                sub_scores.append(3.5)
                parts.append(f"P/E {pe:.1f}× → high (absolute band)")
    else:
        missing.append("P/E")

    if pb is not None:
        if pb_avg is not None and pb_avg > 0:
            used_history = True
            ratio = pb / pb_avg
            if ratio <= VALUATION_DISCOUNT:
                sub_scores.append(8.0)
                parts.append(f"P/B {pb:.2f}× below own avg {pb_avg:.2f}×")
            elif ratio <= VALUATION_PREMIUM:
                sub_scores.append(6.0)
                parts.append(f"P/B {pb:.2f}× near own avg {pb_avg:.2f}×")
            else:
                sub_scores.append(4.0)
                parts.append(f"P/B {pb:.2f}× above own avg {pb_avg:.2f}×")
        else:
            if pb <= PB_LOW:
                sub_scores.append(8.0)
                parts.append(f"P/B {pb:.2f}× → relatively low (absolute band)")
            elif pb <= PB_MODERATE:
                sub_scores.append(6.5)
                parts.append(f"P/B {pb:.2f}× → moderate (absolute band)")
            elif pb <= PB_HIGH:
                sub_scores.append(5.0)
                parts.append(f"P/B {pb:.2f}× → elevated (absolute band)")
            else:
                sub_scores.append(3.5)
                parts.append(f"P/B {pb:.2f}× → high (absolute band)")
    else:
        missing.append("P/B")

    if not sub_scores:
        return None, "Insufficient data"

    score = round(_avg_available(sub_scores), 1)
    rationale = "; ".join(parts)
    if not used_history and (pe is not None or pb is not None):
        rationale += " (historical averages unavailable — absolute bands used)"
    if missing:
        rationale += f" (missing: {', '.join(missing)})"
    return score, rationale


def score_news_sentiment(sentiment_result: dict) -> Tuple[Optional[float], str]:
    """Map keyword sentiment score to /10 with rationale."""
    score = sentiment_result.get("sentiment_score")
    pos = sentiment_result.get("positive_count", 0)
    neg = sentiment_result.get("negative_count", 0)
    neu = sentiment_result.get("neutral_count", 0)

    if score is None:
        return None, "Insufficient data — no headlines available"

    rationale = (
        f"Keyword heuristic: {pos} positive, {neg} negative, {neu} neutral "
        f"headlines → {score}/10"
    )
    return score, rationale


def compute_all_scores(metrics: dict, snapshot: dict, sentiment_result: dict) -> Dict[str, Any]:
    """Compute all six component scores."""
    growth_s, growth_r = score_growth(metrics)
    prof_s, prof_r = score_profitability(metrics)
    bs_s, bs_r = score_balance_sheet(
        metrics,
        sector=snapshot.get("sector"),
        industry=snapshot.get("industry"),
    )
    cf_s, cf_r = score_cash_flow(metrics)
    val_s, val_r = score_valuation(metrics, snapshot)
    news_s, news_r = score_news_sentiment(sentiment_result)

    return {
        "growth": {"score": growth_s, "rationale": growth_r},
        "profitability": {"score": prof_s, "rationale": prof_r},
        "balance_sheet": {"score": bs_s, "rationale": bs_r},
        "cash_flow": {"score": cf_s, "rationale": cf_r},
        "valuation": {"score": val_s, "rationale": val_r},
        "news_sentiment": {"score": news_s, "rationale": news_r},
    }


def overall_summary(scores: dict) -> list:
    """
    Return component scores for display — no blended verdict.

    Each item: {name, score, rationale}
    """
    labels = {
        "growth": "Growth",
        "profitability": "Profitability",
        "balance_sheet": "Balance Sheet",
        "cash_flow": "Cash Flow Quality",
        "valuation": "Valuation Comfort",
        "news_sentiment": "News Sentiment",
    }
    summary = []
    for key, label in labels.items():
        entry = scores.get(key, {})
        summary.append({
            "name": label,
            "key": key,
            "score": entry.get("score"),
            "rationale": entry.get("rationale", "Insufficient data"),
        })
    return summary


# ---------------------------------------------------------------------------
# Display labels & risk level (derived from existing component scores)
# ---------------------------------------------------------------------------
SCORE_LABEL_STRONG = 7.5
SCORE_LABEL_AVERAGE = 5.5
SCORE_LABEL_WEAK = 4.0

RISK_LOW_THRESHOLD = 7.0
RISK_HIGH_THRESHOLD = 5.0


def score_label(score: Optional[float]) -> str:
    """
    Map a /10 component score to a short display label.

    Strong ≥ 7.5 | Average 5.5–7.5 | Weak 4.0–5.5 | Watch < 4.0 or missing.
    """
    if score is None:
        return "Watch"
    if score >= SCORE_LABEL_STRONG:
        return "Strong"
    if score >= SCORE_LABEL_AVERAGE:
        return "Average"
    if score >= SCORE_LABEL_WEAK:
        return "Weak"
    return "Watch"


def derive_final_category(scores: dict) -> str:
    """
    Analytical bucket from fundamental component scores — not a buy/sell call.

    Same transparent rules as the rule-based memo generator.
    """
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


def derive_risk_level(scores: dict) -> Tuple[str, str]:
    """
    Risk level from Balance Sheet Score + Cash Flow Quality Score only.

    Low: both ≥ 7.0 | High: either < 5.0 or average < 5.0 | else Moderate.
    Returns (level, one-line rationale).
    """
    bs = scores.get("balance_sheet", {}).get("score")
    cf = scores.get("cash_flow", {}).get("score")

    if bs is None and cf is None:
        return "Moderate", "Balance sheet and cash flow scores unavailable — default Moderate"

    available = [s for s in (bs, cf) if s is not None]
    avg = sum(available) / len(available)

    if bs is not None and cf is not None:
        if bs >= RISK_LOW_THRESHOLD and cf >= RISK_LOW_THRESHOLD:
            return (
                "Low",
                f"Balance Sheet {bs}/10 and Cash Flow {cf}/10 both ≥ {RISK_LOW_THRESHOLD}",
            )
        if bs < RISK_HIGH_THRESHOLD or cf < RISK_HIGH_THRESHOLD or avg < RISK_HIGH_THRESHOLD:
            return (
                "High",
                f"Balance Sheet {bs}/10 and/or Cash Flow {cf}/10 below {RISK_HIGH_THRESHOLD} "
                f"(avg {avg:.1f})",
            )
        return (
            "Moderate",
            f"Balance Sheet {bs}/10 and Cash Flow {cf}/10 between risk bands",
        )

    single = available[0]
    if single >= RISK_LOW_THRESHOLD:
        return "Moderate", f"Only one risk input available ({single}/10) — conservative Moderate"
    if single < RISK_HIGH_THRESHOLD:
        return "High", f"Only one risk input available ({single}/10) below {RISK_HIGH_THRESHOLD}"
    return "Moderate", f"Only one risk input available ({single}/10) — Moderate"
