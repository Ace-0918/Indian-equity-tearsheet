"""
Data fetchers: yfinance fundamentals and Google News RSS.

Functions are defensive — network failures degrade to None/empty, never crash.
Caching is applied at the app layer via st.cache_data.
"""

from __future__ import annotations

import re
import time
from typing import Any, Dict, List, Optional
from urllib.parse import quote_plus

import feedparser
import pandas as pd
import requests
import yfinance as yf
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry


def get_session():
    session = requests.Session()
    retry = Retry(
        total=3,
        backoff_factor=1,
        status_forcelist=[429, 500, 502, 503, 504]
    )
    adapter = HTTPAdapter(max_retries=retry)
    session.mount('http://', adapter)
    session.mount('https://', adapter)
    session.headers.update({
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) '
                      'AppleWebKit/537.36 (KHTML, like Gecko) '
                      'Chrome/120.0.0.0 Safari/537.36',
        'Accept': 'text/html,application/xhtml+xml,application/xml;'
                  'q=0.9,image/webp,*/*;q=0.8',
        'Accept-Language': 'en-US,en;q=0.5',
        'Accept-Encoding': 'gzip, deflate, br',
        'Connection': 'keep-alive',
    })
    return session


def normalise_ticker(raw: str) -> str:
    """
    Normalise an Indian equity ticker for yfinance.

    Accepted formats:
    - NSE: ``TCS.NS``, ``RELIANCE.NS``
    - BSE: ``500325.BO``, ``GULFOILLUB.BO``
    - Bare NSE symbol: ``TCS`` → ``TCS.NS``
    - Bare BSE numeric code: ``500325`` → ``500325.BO``

    Uppercases the symbol portion. Returns stripped input unchanged if already
    suffixed with ``.NS`` or ``.BO``.
    """
    if not raw or not isinstance(raw, str):
        return ""

    ticker = raw.strip().upper()
    if not ticker:
        return ""

    if ticker.endswith(".NS") or ticker.endswith(".BO"):
        return ticker

    if ticker.isdigit():
        return f"{ticker}.BO"

    return f"{ticker}.NS"


def _safe_info_value(info: dict, *keys, default=None):
    """Return first present, non-None value from info dict keys."""
    if not info:
        return default
    for key in keys:
        val = info.get(key)
        if val is not None:
            try:
                if isinstance(val, (int, float)) and val != val:
                    continue
                return val
            except (TypeError, ValueError):
                continue
    return default


def _df_cell(df: Optional[pd.DataFrame], row_label: str, col_idx: int = 0):
    """Safely read a cell from a yfinance financial statement DataFrame."""
    if df is None or df.empty:
        return None
    if row_label not in df.index:
        for idx in df.index:
            if str(idx).lower() == row_label.lower():
                row_label = idx
                break
        else:
            return None
    try:
        cols = list(df.columns)
        if col_idx >= len(cols):
            return None
        val = df.loc[row_label, cols[col_idx]]
        if pd.isna(val):
            return None
        return float(val)
    except (KeyError, IndexError, TypeError, ValueError):
        return None


def _find_row(df: Optional[pd.DataFrame], *candidates: str) -> Optional[str]:
    """Find first matching row label in a statement DataFrame."""
    if df is None or df.empty:
        return None
    index_lower = {str(i).lower(): i for i in df.index}
    for cand in candidates:
        if cand.lower() in index_lower:
            return index_lower[cand.lower()]
    return None


def _get_period_value(df: Optional[pd.DataFrame], row_candidates: tuple, col_idx: int = 0) -> Optional[float]:
    if df is None or df.empty:
        return None
    row = _find_row(df, *row_candidates)
    if row is None:
        return None
    return _df_cell(df, row, col_idx)


def fetch_snapshot(ticker: str) -> Optional[Dict[str, Any]]:
    """
    Fetch company snapshot from yfinance Ticker.info.

    Returns None if ticker is invalid or info is empty.
    """
    try:
        t = yf.Ticker(ticker, session=get_session())
        info = t.info or {}
        if not info:
            time.sleep(2)
            t = yf.Ticker(ticker, session=get_session())
            info = t.info or {}
    except Exception:
        return None

    if not info or info.get("regularMarketPrice") is None and info.get("currentPrice") is None:
        if not info.get("longName") and not info.get("shortName"):
            return None

    price = _safe_info_value(info, "currentPrice", "regularMarketPrice")
    market_cap = _safe_info_value(info, "marketCap")
    pe = _safe_info_value(info, "trailingPE", "forwardPE")
    pb = _safe_info_value(info, "priceToBook")
    div_yield = _safe_info_value(info, "dividendYield")
    if div_yield is not None and div_yield < 1:
        div_yield = div_yield * 100

    eps = _safe_info_value(info, "trailingEps", "epsTrailingTwelveMonths")
    bvps = _safe_info_value(info, "bookValue")

    pe_history = []
    pb_history = []
    try:
        hist = t.history(period="5y")
        if hist is not None and not hist.empty and "Close" in hist.columns:
            closes = hist["Close"].dropna()
            if eps and eps > 0:
                pe_history = (closes / eps).dropna().tolist()
            if bvps and bvps > 0:
                pb_history = (closes / bvps).dropna().tolist()
    except Exception:
        pass

    pe_avg = sum(pe_history) / len(pe_history) if pe_history else None
    pb_avg = sum(pb_history) / len(pb_history) if pb_history else None

    return {
        "ticker": ticker,
        "name": _safe_info_value(info, "longName", "shortName", default=ticker),
        "sector": _safe_info_value(info, "sector"),
        "industry": _safe_info_value(info, "industry"),
        "description": _safe_info_value(info, "longBusinessSummary"),
        "current_price": price,
        "market_cap": market_cap,
        "fifty_two_week_high": _safe_info_value(info, "fiftyTwoWeekHigh"),
        "fifty_two_week_low": _safe_info_value(info, "fiftyTwoWeekLow"),
        "trailing_pe": pe,
        "price_to_book": pb,
        "dividend_yield": div_yield,
        "eps": eps,
        "book_value_per_share": bvps,
        "ev_ebitda": _safe_info_value(info, "enterpriseToEbitda"),
        "pe_avg_history": pe_avg,
        "pb_avg_history": pb_avg,
        "raw_info": info,
    }


def fetch_financials(ticker: str) -> Dict[str, Any]:
    """
    Fetch financial statements and extract scalars for calculations.

    Uses the two most recent annual columns when available. If only quarterly
    data exists, falls back to the two latest quarterly columns (noted in
    ``period_note``).

    Returns statement DataFrames plus latest/prior scalars. Missing fields are None.
    """
    result: Dict[str, Any] = {
        "income_statement": None,
        "balance_sheet": None,
        "cash_flow": None,
        "period_note": "annual",
        "revenue_current": None,
        "revenue_previous": None,
        "operating_profit_current": None,
        "net_profit_current": None,
        "net_profit_previous": None,
        "ebit_current": None,
        "interest_expense_current": None,
        "eps_current": None,
        "eps_previous": None,
        "shareholder_equity_current": None,
        "total_debt_current": None,
        "total_assets_current": None,
        "current_liabilities_current": None,
        "total_capital_employed": None,
        "cfo_current": None,
        "capex_current": None,
        "cash_and_equivalents": None,
    }

    try:
        t = yf.Ticker(ticker, session=get_session())
        income = t.financials
        balance = t.balance_sheet
        cashflow = t.cashflow

        if income is None or income.empty:
            income = t.quarterly_financials
            result["period_note"] = "quarterly (annual unavailable)"
        if balance is None or balance.empty:
            balance = t.quarterly_balance_sheet
        if cashflow is None or cashflow.empty:
            cashflow = t.quarterly_cashflow

        result["income_statement"] = income
        result["balance_sheet"] = balance
        result["cash_flow"] = cashflow

        rev_curr = _get_period_value(income, ("Total Revenue", "Operating Revenue", "Revenue"), 0)
        rev_prev = _get_period_value(income, ("Total Revenue", "Operating Revenue", "Revenue"), 1)
        op_curr = _get_period_value(
            income,
            ("Operating Income", "EBIT", "Operating Profit"),
            0,
        )
        np_curr = _get_period_value(income, ("Net Income", "Net Income Common Stockholders"), 0)
        np_prev = _get_period_value(income, ("Net Income", "Net Income Common Stockholders"), 1)
        ebit_curr = _get_period_value(income, ("EBIT", "Operating Income"), 0)
        interest = _get_period_value(income, ("Interest Expense", "Interest Expense Non Operating"), 0)

        equity = _get_period_value(
            balance,
            ("Stockholders Equity", "Total Stockholder Equity", "Common Stock Equity"),
            0,
        )
        total_debt = _get_period_value(balance, ("Total Debt", "Long Term Debt And Capital Lease Obligation"), 0)
        if total_debt is None:
            ltd = _get_period_value(balance, ("Long Term Debt",), 0)
            std = _get_period_value(balance, ("Short Long Term Debt", "Current Debt"), 0)
            if ltd is not None or std is not None:
                total_debt = (ltd or 0) + (std or 0)

        total_assets = _get_period_value(balance, ("Total Assets",), 0)
        curr_liab = _get_period_value(balance, ("Current Liabilities", "Total Current Liabilities"), 0)
        cash = _get_period_value(
            balance,
            ("Cash And Cash Equivalents", "Cash Cash Equivalents And Short Term Investments"),
            0,
        )

        cfo = _get_period_value(
            cashflow,
            ("Operating Cash Flow", "Cash Flow From Continuing Operating Activities"),
            0,
        )
        capex = _get_period_value(
            cashflow,
            ("Capital Expenditure", "Capital Expenditures"),
            0,
        )

        tce = None
        if total_assets is not None and curr_liab is not None:
            tce = total_assets - curr_liab
            if tce <= 0:
                tce = None

        info_eps_curr = None
        info_eps_prev = None
        try:
            info = t.info or {}
            info_eps_curr = _safe_info_value(info, "trailingEps", "epsTrailingTwelveMonths")
        except Exception:
            pass

        if np_curr is not None and equity is not None and equity > 0:
            shares_proxy = None
            try:
                shares = _safe_info_value(t.info or {}, "sharesOutstanding")
                if shares:
                    shares_proxy = shares
            except Exception:
                pass
            if shares_proxy:
                eps_from_stmt = np_curr / shares_proxy
                info_eps_curr = info_eps_curr or eps_from_stmt

        result.update({
            "revenue_current": rev_curr,
            "revenue_previous": rev_prev,
            "operating_profit_current": op_curr,
            "net_profit_current": np_curr,
            "net_profit_previous": np_prev,
            "ebit_current": ebit_curr,
            "interest_expense_current": interest,
            "eps_current": info_eps_curr,
            "eps_previous": info_eps_prev,
            "shareholder_equity_current": equity,
            "total_debt_current": total_debt,
            "total_assets_current": total_assets,
            "current_liabilities_current": curr_liab,
            "total_capital_employed": tce,
            "cfo_current": cfo,
            "capex_current": capex,
            "cash_and_equivalents": cash,
        })
    except Exception:
        pass

    return result


def _strip_google_source_suffix(title: str) -> str:
    """Remove trailing ' - SourceName' that Google News appends."""
    if not title:
        return title
    return re.sub(r"\s+-\s+[^-]+$", "", title).strip()


def fetch_news(company_name: str, limit: int = 5) -> List[Dict[str, str]]:
    """
    Fetch recent headlines from Google News RSS (no API key).

    Returns list of {title, link, source, published}. Empty list on failure.
    """
    if not company_name:
        return []

    query = quote_plus(f"{company_name} stock India")
    url = (
        f"https://news.google.com/rss/search?q={query}"
        f"&hl=en-IN&gl=IN&ceid=IN:en"
    )

    try:
        feed = feedparser.parse(url)
        items = []
        for entry in feed.entries[:limit]:
            title = _strip_google_source_suffix(entry.get("title", ""))
            link = entry.get("link", "")
            published = entry.get("published", entry.get("updated", ""))
            source = ""
            if hasattr(entry, "source") and entry.source:
                source = getattr(entry.source, "title", "") or str(entry.source)
            if not source and " - " in entry.get("title", ""):
                source = entry.get("title", "").rsplit(" - ", 1)[-1]
            items.append({
                "title": title,
                "link": link,
                "source": source,
                "published": published,
            })
        return items
    except Exception:
        return []


def fetch_news_by_query(query: str, limit: int = 5) -> List[Dict[str, str]]:
    """
    Fetch headlines for an arbitrary Google News RSS search query.

    Same format as fetch_news — no API key required.
    """
    if not query or not isinstance(query, str):
        return []

    q = quote_plus(query.strip())
    url = f"https://news.google.com/rss/search?q={q}&hl=en-IN&gl=IN&ceid=IN:en"

    try:
        feed = feedparser.parse(url)
        items = []
        for entry in feed.entries[:limit]:
            title = _strip_google_source_suffix(entry.get("title", ""))
            link = entry.get("link", "")
            published = entry.get("published", entry.get("updated", ""))
            source = ""
            if hasattr(entry, "source") and entry.source:
                source = getattr(entry.source, "title", "") or str(entry.source)
            if not source and " - " in entry.get("title", ""):
                source = entry.get("title", "").rsplit(" - ", 1)[-1]
            items.append({
                "title": title,
                "link": link,
                "source": source,
                "published": published,
            })
        return items
    except Exception:
        return []
