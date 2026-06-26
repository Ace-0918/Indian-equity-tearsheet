"""
Promoter, director, and governance research helpers.

No scraping — search links and rule-based checklist flags only.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional
from urllib.parse import quote_plus


def extract_officers(snapshot: dict) -> List[Dict[str, Any]]:
    """
    Extract company officers from yfinance raw_info when available.

    Returns list of {name, title, age, year_born, total_pay}.
    """
    info = snapshot.get("raw_info") or {}
    officers = info.get("companyOfficers") or []
    result = []
    for off in officers:
        if not isinstance(off, dict):
            continue
        result.append({
            "name": off.get("name") or "Data not available",
            "title": off.get("title") or off.get("position") or "Data not available",
            "age": off.get("age"),
            "year_born": off.get("yearBorn"),
            "total_pay": off.get("totalPay"),
        })
    return result


def _google_url(query: str) -> str:
    return f"https://www.google.com/search?q={quote_plus(query)}"


def build_research_links(
    company_name: str,
    promoter_name: str = "",
    din: str = "",
) -> List[Dict[str, str]]:
    """Generate manual research search links (no automated lookup)."""
    links = []
    name = (promoter_name or "").strip()
    din_clean = (din or "").strip()
    co = (company_name or "").strip()

    if name:
        links.append({"label": f'Google: "{name}" DIN', "url": _google_url(f"{name} DIN")})
        links.append({"label": f'Google: "{name}" LinkedIn', "url": _google_url(f"{name} LinkedIn")})
        links.append({
            "label": f'Google: "{name}" directorships MCA',
            "url": _google_url(f"{name} directorships MCA"),
        })
        if co:
            links.append({
                "label": f'Google: "{name}" annual report {co}',
                "url": _google_url(f"{name} annual report {co}"),
            })
    if din_clean:
        links.append({"label": f'Google: DIN {din_clean} MCA', "url": _google_url(f"DIN {din_clean} MCA")})
    if co:
        links.append({
            "label": f'Google: "{co}" promoter holding',
            "url": _google_url(f"{co} promoter holding"),
        })
        links.append({
            "label": f'Google: "{co}" annual report board of directors',
            "url": _google_url(f"{co} annual report board of directors"),
        })
    return links


def _headline_auditor_flag(headlines: list) -> Optional[str]:
    keywords = ("auditor", "resignation", "resigned", "statutory auditor")
    for h in headlines or []:
        title = (h.get("title") or "").lower()
        if any(kw in title for kw in keywords):
            return h.get("title", "Auditor-related headline found")
    return None


def governance_checklist(snapshot: dict, headlines: list) -> List[Dict[str, str]]:
    """
    Rule-based governance flags from available yfinance info and headlines.

    Does not claim verified details beyond sourced fields.
    """
    info = snapshot.get("raw_info") or {}
    flags = []

    pledge = info.get("heldPercentInsiders")
    if pledge is not None:
        flags.append({
            "flag": "Promoter / insider holding (yfinance)",
            "status": f"{pledge * 100:.1f}%" if pledge < 1 else f"{pledge:.1f}%",
            "note": "From yfinance heldPercentInsiders — verify in shareholding pattern.",
        })
    else:
        flags.append({
            "flag": "Promoter holding",
            "status": "Data not available",
            "note": "Check BSE/NSE shareholding pattern and annual report.",
        })

    pledge_pct = info.get("pledgedPercent")
    if pledge_pct is not None:
        flags.append({
            "flag": "Promoter pledge",
            "status": f"{pledge_pct * 100:.1f}%" if pledge_pct < 1 else f"{pledge_pct:.1f}%",
            "note": "From yfinance if reported — verify in exchange filings.",
        })
    else:
        flags.append({
            "flag": "Promoter pledge",
            "status": "Data not available",
            "note": "Requires annual report / exchange disclosure review.",
        })

    flags.append({
        "flag": "Related party transactions",
        "status": "Requires annual report review",
        "note": "Not available in yfinance — check notes to accounts manually.",
    })

    auditor_hit = _headline_auditor_flag(headlines)
    flags.append({
        "flag": "Auditor resignation / news",
        "status": "Flagged in headlines" if auditor_hit else "No keyword match in recent headlines",
        "note": auditor_hit or "Scan recent annual report auditor section.",
    })

    officers = extract_officers(snapshot)
    if officers:
        flags.append({
            "flag": "Management continuity",
            "status": f"{len(officers)} officer(s) listed in yfinance",
            "note": "Officer list available — review tenure in annual report.",
        })
    else:
        flags.append({
            "flag": "Management continuity",
            "status": "Officer data not available",
            "note": "Check board composition in latest annual report.",
        })

    flags.append({
        "flag": "Data availability risk",
        "status": "Moderate for Indian mid/small caps",
        "note": "yfinance coverage is uneven — primary-source verification recommended.",
    })

    return flags


def build_governance_summary(snapshot: dict, headlines: list, officers: list) -> str:
    """Plain-text governance summary for HTML export."""
    checklist = governance_checklist(snapshot, headlines)
    lines = ["Governance checklist (rule-based, public data only):"]
    for item in checklist:
        lines.append(f"- {item['flag']}: {item['status']} — {item['note']}")
    if officers:
        lines.append(f"- Officers on record (yfinance): {len(officers)}")
    else:
        lines.append("- Officers on record: Data not available")
    lines.append(
        "Director/promoter deep-dive requires manual annual report and MCA searches."
    )
    return "\n".join(lines)


PROMOTER_NEWS_CATEGORIES = [
    ("General News", "{name} {company}"),
    (
        "Legal / Regulatory Flags",
        "{name} fraud OR probe OR case OR court OR ED OR CBI OR SEBI",
    ),
    (
        "Public Statements & Views",
        "{name} interview OR views OR speech OR statement",
    ),
    (
        "Social / Philanthropic Activity",
        "{name} philanthropy OR foundation OR social",
    ),
]


def fetch_promoter_news_categories(
    promoter_name: str,
    company_name: str,
    limit: int = 5,
) -> Dict[str, Any]:
    """
    Fetch promoter news in four categories via Google News RSS.

    Research helper only — no scraping beyond public RSS.
    """
    from modules.data_fetch import fetch_news_by_query
    from modules.sentiment import classify_headline, score_headlines

    name = (promoter_name or "").strip()
    company = (company_name or "").strip()
    if not name:
        return {}

    result = {}
    for label, template in PROMOTER_NEWS_CATEGORIES:
        query = template.format(name=name, company=company)
        headlines = fetch_news_by_query(query, limit=limit)
        sentiment = score_headlines(headlines)
        result[label] = {
            "headlines": headlines,
            "sentiment": sentiment,
        }
    return result
