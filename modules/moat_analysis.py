"""
Rule-based moat & competitive advantage assessment.

Uses pre-computed metrics only — no LLM, no invented data.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

ROCE_MOAT_THRESHOLD = 20.0
ROE_MOAT_THRESHOLD = 15.0
DE_LOW_THRESHOLD = 0.5
MARGIN_STABLE_TOLERANCE = 2.0

MOAT_TYPES = [
    "Brand strength",
    "Switching cost",
    "Cost advantage",
    "Scale advantage",
    "Distribution advantage",
    "Network effect",
    "Regulatory/license advantage",
    "Technology/IP advantage",
    "Customer stickiness",
]


def _signal_roce(metrics: dict) -> Optional[bool]:
    roce = metrics.get("roce")
    if roce is None:
        return None
    return roce >= ROCE_MOAT_THRESHOLD


def _signal_roe(metrics: dict) -> Optional[bool]:
    roe = metrics.get("roe")
    if roe is None:
        return None
    return roe >= ROE_MOAT_THRESHOLD


def _signal_low_debt(metrics: dict) -> Optional[bool]:
    de = metrics.get("debt_equity")
    if de is None:
        return None
    return de < DE_LOW_THRESHOLD


def _signal_fcf(metrics: dict) -> Optional[bool]:
    fcf = metrics.get("free_cash_flow")
    if fcf is None:
        return None
    return fcf > 0


def _signal_revenue_growth(metrics: dict) -> Optional[bool]:
    rg = metrics.get("revenue_growth")
    if rg is None:
        return None
    return rg > 5.0


def _signal_margin(metrics: dict) -> Optional[bool]:
    opm = metrics.get("operating_margin")
    if opm is None:
        return None
    return opm >= 12.0


def _infer_moat_type(snapshot: dict, metrics: dict, signals: dict) -> str:
    industry = (snapshot.get("industry") or "").lower()
    sector = (snapshot.get("sector") or "").lower()
    text = f"{sector} {industry}"

    if any(k in text for k in ("bank", "nbfc", "insurance", "financial")):
        return "Regulatory/license advantage"
    if any(k in text for k in ("software", "it services", "technology")):
        if signals.get("switching"):
            return "Switching cost"
        return "Technology/IP advantage"
    if any(k in text for k in ("consumer", "fmcg", "brand")):
        return "Brand strength"
    if any(k in text for k in ("retail", "distribution", "logistics")):
        return "Distribution advantage"
    if signals.get("scale") and signals.get("cost"):
        return "Scale advantage"
    if signals.get("roce") and signals.get("margin"):
        return "Cost advantage"
    if signals.get("fcf") and signals.get("roe"):
        return "Customer stickiness"
    return "Scale advantage"


def analyze_moat(
    metrics: dict,
    snapshot: dict,
    scores: dict,
    sentiment: dict,
) -> Dict[str, Any]:
    """
    Rule-based moat assessment from available financial data.

    Returns strength, likely type, evidence, weakeners, and summary text.
    """
    evidence: List[str] = []
    weakeners: List[str] = []
    positive_count = 0
    negative_count = 0
    available_count = 0

    checks = [
        ("ROCE ≥ 20%", _signal_roce(metrics)),
        ("ROE ≥ 15%", _signal_roe(metrics)),
        ("Operating margin healthy (≥ 12%)", _signal_margin(metrics)),
        ("Low leverage (D/E < 0.5)", _signal_low_debt(metrics)),
        ("Positive free cash flow", _signal_fcf(metrics)),
        ("Revenue growth > 5%", _signal_revenue_growth(metrics)),
    ]

    signals_map = {
        "roce": _signal_roce(metrics),
        "roe": _signal_roe(metrics),
        "margin": _signal_margin(metrics),
        "cost": _signal_low_debt(metrics),
        "fcf": _signal_fcf(metrics),
        "scale": _signal_revenue_growth(metrics),
        "switching": metrics.get("operating_margin") is not None and metrics.get("operating_margin", 0) >= 15,
    }

    for label, result in checks:
        if result is None:
            evidence.append(f"{label}: data not available")
            continue
        available_count += 1
        if result:
            positive_count += 1
            evidence.append(f"{label}: supports moat")
        else:
            negative_count += 1
            evidence.append(f"{label}: does not support moat")
            weakeners.append(f"Weak reading on {label.lower()}")

    sector = snapshot.get("sector") or "Data not available"
    industry = snapshot.get("industry") or "Data not available"
    evidence.append(f"Sector/industry context: {sector} — {industry}")

    sent_score = sentiment.get("sentiment_score")
    if sent_score is not None:
        evidence.append(f"News sentiment score: {sent_score}/10 (keyword heuristic)")
        if sent_score < 5:
            weakeners.append("Negative-leaning recent news sentiment")
    else:
        evidence.append("News sentiment: no headlines available")

    if available_count == 0:
        strength = "Insufficient Data"
    elif positive_count >= 4:
        strength = "Strong"
    elif positive_count >= 2:
        strength = "Moderate"
    else:
        strength = "Weak"

    likely_type = _infer_moat_type(snapshot, metrics, signals_map)

    type_scores: Dict[str, int] = {t: 0 for t in MOAT_TYPES}
    type_scores[likely_type] += 3
    if signals_map.get("roce"):
        type_scores["Cost advantage"] += 1
        type_scores["Scale advantage"] += 1
    if signals_map.get("margin"):
        type_scores["Brand strength"] += 1
    if signals_map.get("switching"):
        type_scores["Switching cost"] += 2
    if "bank" in (industry + sector).lower():
        type_scores["Regulatory/license advantage"] += 2

    if not weakeners:
        weakeners.append("Rising competition or margin compression in the sector")
        weakeners.append("Higher leverage or weakening cash conversion")

    summary = (
        f"Based on available public financials, moat strength is assessed as **{strength}**. "
        f"The most likely moat type is **{likely_type}**, inferred from profitability, "
        f"balance-sheet signals, and sector context. This is a heuristic view — confirm "
        f"with annual reports and industry research. Not investment advice."
    )

    moat_type_notes = {t: ("Likely" if t == likely_type else "Possible" if type_scores[t] > 0 else "—") for t in MOAT_TYPES}

    radar_scores = {}
    for t in MOAT_TYPES:
        note = moat_type_notes[t]
        if note == "Likely":
            radar_scores[t] = 3
        elif note == "Possible":
            radar_scores[t] = 2
        elif type_scores[t] > 0:
            radar_scores[t] = 1
        else:
            radar_scores[t] = 0

    return {
        "strength": strength,
        "likely_moat_type": likely_type,
        "moat_type_notes": moat_type_notes,
        "radar_scores": radar_scores,
        "evidence": evidence,
        "weakeners": weakeners,
        "summary": summary,
        "positive_signals": positive_count,
        "available_signals": available_count,
    }
