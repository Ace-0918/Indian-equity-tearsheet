"""
Annual financial history builder (3–5 year March year-ended view).

Uses yfinance annual statements; computes ratios via modules.calculations.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple

import pandas as pd
import yfinance as yf

from modules import calculations as calc

FINANCIAL_KEYWORDS = (
    "bank",
    "banks",
    "financial services",
    "nbfc",
    "credit",
    "lending",
    "finance",
    "insurance",
    "capital markets",
)


def is_financial_company(sector: Optional[str], industry: Optional[str]) -> bool:
    """Detect banks, NBFCs, and lending companies from sector/industry text."""
    text = f"{sector or ''} {industry or ''}".lower()
    return any(kw in text for kw in FINANCIAL_KEYWORDS)


def _find_row(df: Optional[pd.DataFrame], *candidates: str) -> Optional[str]:
    if df is None or df.empty:
        return None
    index_lower = {str(i).lower(): i for i in df.index}
    for cand in candidates:
        if cand.lower() in index_lower:
            return index_lower[cand.lower()]
    return None


def _cell(df: Optional[pd.DataFrame], row_candidates: tuple, col_idx: int) -> Optional[float]:
    if df is None or df.empty:
        return None
    row = _find_row(df, *row_candidates)
    if row is None:
        return None
    try:
        cols = list(df.columns)
        if col_idx >= len(cols):
            return None
        val = df.loc[row, cols[col_idx]]
        if pd.isna(val):
            return None
        return float(val)
    except (KeyError, IndexError, TypeError, ValueError):
        return None


def _year_label(col) -> str:
    try:
        if hasattr(col, "year"):
            return f"Mar {col.year}"
        return str(col)[:10]
    except Exception:
        return str(col)


def _fmt_num(value: Optional[float], kind: str = "currency") -> str:
    if value is None:
        return "Data not available"
    try:
        if kind == "pct":
            return f"{value:.1f}%"
        if kind == "ratio":
            return f"{value:.2f}"
        if kind == "times":
            return f"{value:.1f}×"
        v = float(value)
        if abs(v) >= 1e7:
            return f"₹{v/1e7:.2f} Cr"
        if abs(v) >= 1e5:
            return f"₹{v/1e5:.2f} L"
        return f"₹{v:,.0f}"
    except (TypeError, ValueError):
        return "Data not available"


def _fetch_annual_statements(ticker: str, financials: dict) -> Tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Prefer annual statements; fall back to cached financials DataFrames."""
    income = balance = cashflow = None
    try:
        t = yf.Ticker(ticker)
        income = t.financials
        balance = t.balance_sheet
        cashflow = t.cashflow
    except Exception:
        pass

    if income is None or income.empty:
        income = financials.get("income_statement")
    if balance is None or balance.empty:
        balance = financials.get("balance_sheet")
    if cashflow is None or cashflow.empty:
        cashflow = financials.get("cash_flow")

    return income, balance, cashflow


def _non_financial_year(
    income: pd.DataFrame,
    balance: pd.DataFrame,
    cashflow: pd.DataFrame,
    col_idx: int,
    info: dict,
) -> Dict[str, str]:
    revenue = _cell(income, ("Total Revenue", "Operating Revenue", "Revenue"), col_idx)
    ebitda = _cell(income, ("EBITDA", "Normalized EBITDA"), col_idx)
    op_profit = _cell(income, ("Operating Income", "EBIT", "Operating Profit"), col_idx)
    pat = _cell(income, ("Net Income", "Net Income Common Stockholders"), col_idx)
    total_assets = _cell(balance, ("Total Assets",), col_idx)
    total_liab = _cell(balance, ("Total Liabilities Net Minority Interest", "Total Liab"), col_idx)
    equity = _cell(
        balance,
        ("Stockholders Equity", "Total Stockholder Equity", "Common Stock Equity"),
        col_idx,
    )
    total_debt = _cell(balance, ("Total Debt", "Long Term Debt And Capital Lease Obligation"), col_idx)
    if total_debt is None:
        ltd = _cell(balance, ("Long Term Debt",), col_idx)
        std = _cell(balance, ("Short Long Term Debt", "Current Debt"), col_idx)
        if ltd is not None or std is not None:
            total_debt = (ltd or 0) + (std or 0)
    cash = _cell(
        balance,
        ("Cash And Cash Equivalents", "Cash Cash Equivalents And Short Term Investments"),
        col_idx,
    )
    investments = _cell(
        balance,
        ("Investments And Advances", "Long Term Investments", "Investmentin Financial Assets"),
        col_idx,
    )
    cfo = _cell(cashflow, ("Operating Cash Flow", "Cash Flow From Continuing Operating Activities"), col_idx)
    capex = _cell(cashflow, ("Capital Expenditure", "Capital Expenditures"), col_idx)
    ebit = _cell(income, ("EBIT", "Operating Income"), col_idx)
    curr_liab = _cell(balance, ("Current Liabilities", "Total Current Liabilities"), col_idx)

    tce = None
    if total_assets is not None and curr_liab is not None and (total_assets - curr_liab) > 0:
        tce = total_assets - curr_liab

    fcf = calc.free_cash_flow(cfo, capex)
    roe = calc.roe(pat, equity)
    roce = calc.roce(ebit, tce)
    de = calc.debt_equity(total_debt, equity)
    opm = calc.operating_margin(op_profit, revenue)
    npm = calc.net_margin(pat, revenue)

    op_display = _fmt_num(ebitda) if ebitda is not None else _fmt_num(op_profit)

    return {
        "Revenue / Sales": _fmt_num(revenue),
        "Operating Profit / EBITDA": op_display,
        "PAT / Net Profit": _fmt_num(pat),
        "Total Assets": _fmt_num(total_assets),
        "Total Liabilities": _fmt_num(total_liab),
        "Shareholder Equity": _fmt_num(equity),
        "Total Debt": _fmt_num(total_debt),
        "Cash & Cash Equivalents": _fmt_num(cash),
        "Investments": _fmt_num(investments) if investments is not None else "Data not available",
        "CFO": _fmt_num(cfo),
        "Capex": _fmt_num(capex),
        "Free Cash Flow": _fmt_num(fcf) if fcf is not None else "Data not available",
        "ROE": _fmt_num(roe, "pct") if roe is not None else "Data not available",
        "ROCE": _fmt_num(roce, "pct") if roce is not None else "Data not available",
        "Debt / Equity": _fmt_num(de, "ratio") if de is not None else "Data not available",
        "Operating Margin": _fmt_num(opm, "pct") if opm is not None else "Data not available",
        "Net Profit Margin": _fmt_num(npm, "pct") if npm is not None else "Data not available",
    }


def _non_financial_year_numeric(
    income: pd.DataFrame,
    balance: pd.DataFrame,
    cashflow: pd.DataFrame,
    col_idx: int,
    info: dict,
) -> Dict[str, Optional[float]]:
    revenue = _cell(income, ("Total Revenue", "Operating Revenue", "Revenue"), col_idx)
    pat = _cell(income, ("Net Income", "Net Income Common Stockholders"), col_idx)
    op_profit = _cell(income, ("Operating Income", "EBIT", "Operating Profit"), col_idx)
    equity = _cell(
        balance,
        ("Stockholders Equity", "Total Stockholder Equity", "Common Stock Equity"),
        col_idx,
    )
    total_debt = _cell(balance, ("Total Debt", "Long Term Debt And Capital Lease Obligation"), col_idx)
    if total_debt is None:
        ltd = _cell(balance, ("Long Term Debt",), col_idx)
        std = _cell(balance, ("Short Long Term Debt", "Current Debt"), col_idx)
        if ltd is not None or std is not None:
            total_debt = (ltd or 0) + (std or 0)
    cfo = _cell(cashflow, ("Operating Cash Flow", "Cash Flow From Continuing Operating Activities"), col_idx)
    capex = _cell(cashflow, ("Capital Expenditure", "Capital Expenditures"), col_idx)
    ebit = _cell(income, ("EBIT", "Operating Income"), col_idx)
    curr_liab = _cell(balance, ("Current Liabilities", "Total Current Liabilities"), col_idx)
    total_assets = _cell(balance, ("Total Assets",), col_idx)
    tce = None
    if total_assets is not None and curr_liab is not None and (total_assets - curr_liab) > 0:
        tce = total_assets - curr_liab
    fcf = calc.free_cash_flow(cfo, capex)
    return {
        "Revenue / Sales": revenue,
        "PAT / Net Profit": pat,
        "PAT": pat,
        "ROE": calc.roe(pat, equity),
        "ROCE": calc.roce(ebit, tce),
        "Free Cash Flow": fcf,
        "Debt / Equity": calc.debt_equity(total_debt, equity),
        "Operating Margin": calc.operating_margin(op_profit, revenue),
    }


def _financial_year_numeric(
    income: pd.DataFrame,
    balance: pd.DataFrame,
    col_idx: int,
    info: dict,
) -> Dict[str, Optional[float]]:
    pat = _cell(income, ("Net Income", "Net Income Common Stockholders"), col_idx)
    equity = _cell(
        balance,
        ("Stockholders Equity", "Total Stockholder Equity", "Common Stock Equity"),
        col_idx,
    )
    total_assets = _cell(balance, ("Total Assets",), col_idx)
    roe = calc.roe(pat, equity)
    roa = calc.roe(pat, total_assets)
    return {
        "PAT": pat,
        "PAT / Net Profit": pat,
        "ROE": roe,
        "ROA": roa,
    }


_IMPROVE_METRICS = {
    "Revenue / Sales", "PAT / Net Profit", "PAT", "ROE", "ROCE", "Free Cash Flow",
}
_INVERT_METRICS = {"Debt / Equity"}
_MARGIN_METRICS = {"Operating Margin"}


def _yoy_style(val_curr, val_prev, invert: bool = False, margin: bool = False) -> str:
    if val_curr is None or val_prev is None:
        return ""
    diff = val_curr - val_prev
    if abs(diff) < 1e-9:
        return "background-color: #f5f5f5;"
    improving = diff > 0
    if invert:
        improving = diff < 0
    if margin:
        improving = diff >= 0
    if improving:
        return "background-color: #d4edda;"
    return "background-color: #f8d7da;"


def style_annual_history_table(df: pd.DataFrame, numeric_rows: dict, years: list) -> pd.io.formats.style.Styler:
    """Apply YoY conditional coloring; leaves unavailable cells uncolored."""

    def _color_row(row):
        metric = row.name
        styles = [""] * len(row)
        nums = numeric_rows.get(metric, [])
        if metric in _IMPROVE_METRICS:
            for i in range(1, min(len(row), len(nums))):
                styles[i] = _yoy_style(nums[i], nums[i - 1])
        elif metric in _INVERT_METRICS:
            for i in range(1, min(len(row), len(nums))):
                styles[i] = _yoy_style(nums[i], nums[i - 1], invert=True)
        elif metric in _MARGIN_METRICS:
            for i in range(1, min(len(row), len(nums))):
                styles[i] = _yoy_style(nums[i], nums[i - 1], margin=True)
        return styles

    if df is None or df.empty:
        return df.style
    return df.style.apply(_color_row, axis=1)


def _financial_year(
    income: pd.DataFrame,
    balance: pd.DataFrame,
    col_idx: int,
    info: dict,
) -> Dict[str, str]:
    interest_earned = _cell(income, ("Interest Income", "Total Interest Income", "Interest Earned"), col_idx)
    interest_expended = _cell(
        income,
        ("Interest Expense", "Interest Expense Non Operating", "Interest Expended"),
        col_idx,
    )
    nii = _cell(income, ("Net Interest Income",), col_idx)
    if nii is None and interest_earned is not None and interest_expended is not None:
        nii = interest_earned - abs(interest_expended)
    pat = _cell(income, ("Net Income", "Net Income Common Stockholders"), col_idx)
    total_assets = _cell(balance, ("Total Assets",), col_idx)
    borrowings = _cell(
        balance,
        ("Total Debt", "Long Term Debt", "Total Deposits And Borrowings"),
        col_idx,
    )
    advances = _cell(
        balance,
        ("Net Loan", "Loans And Advances", "Gross Loan", "Receivables"),
        col_idx,
    )
    deposits = _cell(balance, ("Total Deposits", "Deposits", "Customer Deposits"), col_idx)
    investments = _cell(
        balance,
        ("Investments And Advances", "Long Term Investments", "Investment Securities"),
        col_idx,
    )
    equity = _cell(
        balance,
        ("Stockholders Equity", "Total Stockholder Equity", "Common Stock Equity"),
        col_idx,
    )

    gnpa = info.get("grossNPL") or info.get("grossNonPerformingAssets")
    nnpa = info.get("netNPL") or info.get("netNonPerformingAssets")
    car = info.get("capitalRatio") or info.get("tier1CapitalRatio")
    tier1 = info.get("tier1CapitalRatio")
    roa = calc.roe(pat, total_assets)  # ROA proxy: PAT / assets as % if dedicated ROA unavailable
    roe = calc.roe(pat, equity)

    return {
        "Interest Earned": _fmt_num(interest_earned),
        "Interest Expended": _fmt_num(interest_expended),
        "Net Interest Income (NII)": _fmt_num(nii),
        "PAT": _fmt_num(pat),
        "Total Assets": _fmt_num(total_assets),
        "Borrowings": _fmt_num(borrowings),
        "Advances / Loans": _fmt_num(advances),
        "Deposits": _fmt_num(deposits),
        "Investments": _fmt_num(investments),
        "Capital Adequacy Ratio": _fmt_num(car * 100 if car and car < 1 else car, "pct")
        if car is not None
        else "Data not available",
        "Tier 1 Capital Ratio": _fmt_num(tier1 * 100 if tier1 and tier1 < 1 else tier1, "pct")
        if tier1 is not None
        else "Data not available",
        "GNPA": _fmt_num(gnpa * 100 if gnpa and gnpa < 1 else gnpa, "pct")
        if gnpa is not None
        else "Data not available",
        "NNPA": _fmt_num(nnpa * 100 if nnpa and nnpa < 1 else nnpa, "pct")
        if nnpa is not None
        else "Data not available",
        "ROA": _fmt_num(roa, "pct") if roa is not None else "Data not available",
        "ROE": _fmt_num(roe, "pct") if roe is not None else "Data not available",
    }


def build_annual_history(
    ticker: str,
    financials: dict,
    snapshot: dict,
    max_years: int = 5,
) -> Dict[str, Any]:
    """
    Build annual history table for display and export.

    Returns is_financial flag, year labels, row-oriented data, and a DataFrame.
    """
    sector = snapshot.get("sector")
    industry = snapshot.get("industry")
    is_fin = is_financial_company(sector, industry)
    info = snapshot.get("raw_info") or {}

    income, balance, cashflow = _fetch_annual_statements(ticker, financials)
    ref_df = income if income is not None and not income.empty else balance
    if ref_df is None or ref_df.empty:
        return {
            "is_financial": is_fin,
            "years": [],
            "metrics": [],
            "dataframe": pd.DataFrame(),
            "numeric_rows": {},
            "note": "Annual statement data not available from yfinance.",
        }

    n_cols = min(max_years, len(ref_df.columns))
    years = [_year_label(ref_df.columns[i]) for i in range(n_cols)]

    year_data: List[Dict[str, str]] = []
    for i in range(n_cols):
        if is_fin:
            year_data.append(_financial_year(income, balance, i, info))
        else:
            year_data.append(_non_financial_year(income, balance, cashflow, i, info))

    metric_names = list(year_data[0].keys()) if year_data else []
    rows = []
    table_dict = {"Metric": metric_names}
    for yi, year in enumerate(years):
        table_dict[year] = [year_data[yi].get(m, "Data not available") for m in metric_names]

    df = pd.DataFrame(table_dict).set_index("Metric") if metric_names else pd.DataFrame()

    numeric_rows: Dict[str, List[Optional[float]]] = {}
    for i in range(n_cols):
        if is_fin:
            num = _financial_year_numeric(income, balance, i, info)
        else:
            num = _non_financial_year_numeric(income, balance, cashflow, i, info)
        for k, v in num.items():
            numeric_rows.setdefault(k, []).append(v)

    return {
        "is_financial": is_fin,
        "years": years,
        "metrics": metric_names,
        "dataframe": df,
        "numeric_rows": numeric_rows,
        "note": (
            "Banking / NBFC metrics shown. NPA and CAR from yfinance when available."
            if is_fin
            else "Standard industrial metrics. NPA/GNPA/NNPA are not applicable for this company type."
        ),
    }
