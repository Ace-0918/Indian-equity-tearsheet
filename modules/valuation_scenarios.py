"""
Scenario-based valuation range — not a price target.

All math in pure Python; no LLM involvement.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

SCENARIO_WARNING = (
    "This is a simplified scenario model, not a price target or recommendation."
)


def future_eps(current_eps: float, growth_rate_pct: float, years: int) -> Optional[float]:
    """
    Future EPS = current_eps × (1 + growth_rate) ** years.

    growth_rate_pct is in percent (e.g. 10 for 10%).
    """
    if current_eps is None or years is None or years <= 0:
        return None
    try:
        g = float(growth_rate_pct) / 100.0
        return float(current_eps) * ((1.0 + g) ** int(years))
    except (TypeError, ValueError):
        return None


def implied_value(future_eps_val: float, exit_pe: float) -> Optional[float]:
    """Implied value per share = future EPS × exit P/E."""
    if future_eps_val is None or exit_pe is None or exit_pe <= 0:
        return None
    try:
        return float(future_eps_val) * float(exit_pe)
    except (TypeError, ValueError):
        return None


def upside_pct(implied: float, current_price: float) -> Optional[float]:
    """Upside/downside vs current price in percent."""
    if implied is None or current_price is None or current_price == 0:
        return None
    return ((implied - current_price) / current_price) * 100.0


def default_scenarios(current_pe: Optional[float]) -> Dict[str, Dict[str, float]]:
    """
    Default bear / base / bull assumptions.

    Bear: 5% growth, lower of current P/E or 15×
    Base: 10% growth, current P/E
    Bull: 15% growth, current P/E + 20% (capped at 60×)
    """
    pe = current_pe if current_pe and current_pe > 0 else 20.0
    bear_pe = min(pe, 15.0)
    bull_pe = min(pe * 1.2, 60.0)
    return {
        "Bear": {"growth_rate_pct": 5.0, "exit_pe": bear_pe},
        "Base": {"growth_rate_pct": 10.0, "exit_pe": pe},
        "Bull": {"growth_rate_pct": 15.0, "exit_pe": bull_pe},
    }


def compute_scenario_table(
    current_eps: Optional[float],
    current_price: Optional[float],
    current_pe: Optional[float],
    years: int = 3,
    custom: Optional[Dict[str, Dict[str, float]]] = None,
) -> Dict[str, Any]:
    """
    Build scenario valuation table rows.

    Returns error message if EPS unavailable; otherwise scenarios list and warning.
    """
    if current_eps is None or current_eps <= 0:
        return {
            "computable": False,
            "message": "EPS not available, valuation scenario cannot be calculated.",
            "warning": SCENARIO_WARNING,
            "scenarios": [],
            "years": years,
        }

    assumptions = custom or default_scenarios(current_pe)
    rows: List[Dict[str, Any]] = []

    for case_name, params in assumptions.items():
        g = params.get("growth_rate_pct", 10.0)
        exit_pe = params.get("exit_pe", current_pe or 20.0)
        feps = future_eps(current_eps, g, years)
        impl = implied_value(feps, exit_pe) if feps is not None else None
        ud = upside_pct(impl, current_price) if impl is not None and current_price else None

        rows.append({
            "case": case_name,
            "growth_rate_pct": g,
            "exit_pe": exit_pe,
            "future_eps": feps,
            "implied_value": impl,
            "upside_downside_pct": ud,
        })

    return {
        "computable": True,
        "message": "",
        "warning": SCENARIO_WARNING,
        "scenarios": rows,
        "years": years,
        "current_eps": current_eps,
        "current_price": current_price,
        "current_pe": current_pe,
    }


def format_scenario_display(row: dict) -> Dict[str, str]:
    """Format scenario row for UI tables."""
    def _p(v, suffix=""):
        if v is None:
            return "Data not available"
        if suffix == "%":
            return f"{v:+.1f}%"
        if suffix == "pe":
            return f"{v:.1f}×"
        if suffix == "eps":
            return f"₹{v:.2f}"
        if suffix == "price":
            return f"₹{v:,.2f}"
        return f"{v:.1f}"

    g = row.get("growth_rate_pct")
    return {
        "Case": row.get("case", ""),
        "EPS growth assumption": f"{g:.1f}%" if g is not None else "Data not available",
        "Exit P/E assumption": _p(row.get("exit_pe"), "pe"),
        "Future EPS": _p(row.get("future_eps"), "eps"),
        "Implied Value": _p(row.get("implied_value"), "price"),
        "Upside/Downside vs current price": _p(row.get("upside_downside_pct"), "%"),
    }
