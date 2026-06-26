"""
Pure-Python financial metric calculations.

All functions accept plain numbers and return float or None.
None is returned when inputs are missing or division would be invalid.
"""

from __future__ import annotations

from typing import Optional


def _safe_float(value) -> Optional[float]:
    """Coerce to float; return None for None, NaN, or non-numeric."""
    if value is None:
        return None
    try:
        f = float(value)
        if f != f:  # NaN check
            return None
        return f
    except (TypeError, ValueError):
        return None


def _require_positive_denominator(denominator: Optional[float]) -> bool:
    d = _safe_float(denominator)
    return d is not None and d != 0


# ---------------------------------------------------------------------------
# Growth (returned as percentages, e.g. 12.5 means 12.5%)
# ---------------------------------------------------------------------------


def revenue_growth(current_revenue, previous_revenue) -> Optional[float]:
    """
    Year-over-year revenue growth in percent.

    Returns None if either input is None or previous revenue is zero.
    """
    curr = _safe_float(current_revenue)
    prev = _safe_float(previous_revenue)
    if curr is None or prev is None or prev == 0:
        return None
    return ((curr - prev) / abs(prev)) * 100.0


def profit_growth(current_profit, previous_profit) -> Optional[float]:
    """
    Year-over-year net profit growth in percent.

    Returns None if either input is None or previous profit is zero.
    Negative prior profit is allowed (sign flip handled via abs on denominator).
    """
    curr = _safe_float(current_profit)
    prev = _safe_float(previous_profit)
    if curr is None or prev is None or prev == 0:
        return None
    return ((curr - prev) / abs(prev)) * 100.0


def eps_growth(current_eps, previous_eps) -> Optional[float]:
    """
    Year-over-year EPS growth in percent.

    Returns None if either input is None or previous EPS is zero.
    """
    curr = _safe_float(current_eps)
    prev = _safe_float(previous_eps)
    if curr is None or prev is None or prev == 0:
        return None
    return ((curr - prev) / abs(prev)) * 100.0


def growth_cagr(begin, end, years) -> Optional[float]:
    """
    Compound annual growth rate in percent over *years* periods.

    Returns None if begin is zero/None, end is None, or years <= 0.
    """
    b = _safe_float(begin)
    e = _safe_float(end)
    y = _safe_float(years)
    if b is None or e is None or y is None or b == 0 or y <= 0:
        return None
    if b < 0 and e < 0:
        return None
    if b < 0 or e < 0:
        return None
    return ((e / b) ** (1.0 / y) - 1.0) * 100.0


# ---------------------------------------------------------------------------
# Profitability (percentages)
# ---------------------------------------------------------------------------


def operating_margin(operating_profit, revenue) -> Optional[float]:
    """
    Operating margin in percent: operating profit / revenue × 100.

    Returns None if revenue is None or zero.
    """
    op = _safe_float(operating_profit)
    rev = _safe_float(revenue)
    if op is None or not _require_positive_denominator(rev):
        return None
    return (op / rev) * 100.0


def net_margin(net_profit, revenue) -> Optional[float]:
    """
    Net profit margin in percent: net profit / revenue × 100.

    Returns None if revenue is None or zero.
    """
    np_ = _safe_float(net_profit)
    rev = _safe_float(revenue)
    if np_ is None or not _require_positive_denominator(rev):
        return None
    return (np_ / rev) * 100.0


def roe(net_profit, shareholder_equity) -> Optional[float]:
    """
    Return on equity in percent: net profit / shareholder equity × 100.

    Returns None if equity is None or zero.
    """
    np_ = _safe_float(net_profit)
    eq = _safe_float(shareholder_equity)
    if np_ is None or not _require_positive_denominator(eq):
        return None
    return (np_ / eq) * 100.0


def roce(ebit, total_capital_employed) -> Optional[float]:
    """
    Return on capital employed in percent: EBIT / total capital employed × 100.

    Total capital employed should be computed upstream as
    total assets − current liabilities. Returns None if denominator is None or zero.
    """
    e = _safe_float(ebit)
    tce = _safe_float(total_capital_employed)
    if e is None or not _require_positive_denominator(tce):
        return None
    return (e / tce) * 100.0


# ---------------------------------------------------------------------------
# Balance sheet
# ---------------------------------------------------------------------------


def debt_equity(total_debt, shareholder_equity) -> Optional[float]:
    """
    Debt-to-equity ratio (unitless, e.g. 0.45 means 0.45× equity).

    Returns None if equity is None or zero.
    """
    debt = _safe_float(total_debt)
    eq = _safe_float(shareholder_equity)
    if debt is None or not _require_positive_denominator(eq):
        return None
    return debt / eq


def interest_coverage(ebit, interest_expense) -> Optional[float]:
    """
    Interest coverage in times (e.g. 8.2×): EBIT / interest expense.

    Uses absolute value of interest expense (often reported as positive outflow).
    Returns None if interest expense is None or zero.
    """
    e = _safe_float(ebit)
    ie = _safe_float(interest_expense)
    if e is None or ie is None or ie == 0:
        return None
    return e / abs(ie)


# ---------------------------------------------------------------------------
# Cash flow
# ---------------------------------------------------------------------------


def free_cash_flow(cfo, capex) -> Optional[float]:
    """
    Free cash flow in currency units: CFO + capex.

    Sign convention: yfinance reports capital expenditure as a negative number
    (cash outflow). FCF = CFO + capex therefore equals CFO − |capex|.
    If capex is passed as a positive magnitude, FCF = CFO − capex.

    Returns None if CFO is None. Capex may be None (treated as 0 only if
    explicitly zero; if missing, returns None).
    """
    c = _safe_float(cfo)
    cap = _safe_float(capex)
    if c is None:
        return None
    if cap is None:
        return None
    return c + cap


def cfo_pat_ratio(cfo, net_profit) -> Optional[float]:
    """
    Cash flow from operations to profit-after-tax ratio (unitless).

    Healthy values are typically near or above 1.0. Returns None if
    net profit is None or zero.
    """
    c = _safe_float(cfo)
    np_ = _safe_float(net_profit)
    if c is None or not _require_positive_denominator(np_):
        return None
    return c / np_


# ---------------------------------------------------------------------------
# Valuation
# ---------------------------------------------------------------------------


def pe_ratio(price, eps) -> Optional[float]:
    """
    Price-to-earnings ratio (unitless, e.g. 25.3×).

    Returns None if EPS is None or zero.
    """
    p = _safe_float(price)
    e = _safe_float(eps)
    if p is None or not _require_positive_denominator(e):
        return None
    return p / e


def pb_ratio(price, book_value_per_share) -> Optional[float]:
    """
    Price-to-book ratio (unitless, e.g. 3.1×).

    Returns None if book value per share is None or zero.
    """
    p = _safe_float(price)
    bv = _safe_float(book_value_per_share)
    if p is None or not _require_positive_denominator(bv):
        return None
    return p / bv
