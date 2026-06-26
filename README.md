# AI Indian Equity Tear Sheet Generator

**Educational research assistant, not investment advice.**

A Streamlit research tool for Indian listed equities. Enter a ticker (NSE or BSE), and the app fetches public data, computes financial metrics and transparent scores in **pure Python**, classifies recent news headlines with a keyword heuristic, and produces an analyst-style tear sheet memo.

Gemini is used **only** for narrative synthesis — it never computes ratios or scores. If `GEMINI_API_KEY` is missing or the API call fails, a deterministic rule-based memo is generated instead.

## Features

- Company snapshot (price, market cap, valuation multiples, 52-week range)
- Key metrics table (growth, profitability, leverage, cash flow, valuation)
- Six transparent component scores out of 10 with one-line rationales
- Recent news with keyword sentiment labels
- AI or rule-based tear sheet memo with consistent section headings
- Raw yfinance data expander for auditability

## Setup

```bash
pip install -r requirements.txt
```

Copy the environment template (optional — only needed for Gemini synthesis):

```bash
copy .env.example .env    # Windows
# cp .env.example .env    # macOS/Linux
```

Add your Gemini API key from [Google AI Studio](https://aistudio.google.com/) if you want AI-synthesised memos. The app runs fully without it.

## Run

```bash
streamlit run app.py
```

## Example tickers

| Ticker | Exchange |
|--------|----------|
| `TCS.NS` | NSE — Tata Consultancy Services |
| `RELIANCE.NS` | NSE — Reliance Industries |
| `HDFCBANK.NS` | NSE — HDFC Bank |
| `GULFOILLUB.NS` | NSE — Gulf Oil Lubricants (mid-cap; patchy fundamentals) |
| `500325.BO` | BSE — Reliance Industries (BSE code) |

Bare symbols like `TCS` are normalised to `TCS.NS`. Bare BSE numeric codes like `500325` become `500325.BO`.

## Data limitations

yfinance coverage of Indian company fundamentals is **uneven**, especially for mid and small caps. Balance sheet and quarterly line items are often partial or absent. Any metric that cannot be computed displays **"Data not available"** — the app never shows `NaN`, fabricated zeros, or crashes on missing fields.

## Architecture

```
fetch (yfinance, Google News RSS)
    → calculate (modules/calculations.py — pure Python)
    → score (modules/scoring.py — pure Python, transparent rules)
    → sentiment (modules/sentiment.py — keyword heuristic)
    → synthesise (Gemini OR modules/explain_rulebased.py)
```

Numbers and scores exist **before** any LLM call. Gemini receives pre-computed metrics, scores with rationales, and labelled headlines as text.

## Scoring methodology

All thresholds live in `modules/scoring.py` as auditable constants.

### Growth Score

Based on revenue growth, profit growth, and EPS growth (percent, year-over-year):

| Band | Threshold | Sub-score |
|------|-----------|-----------|
| Excellent | ≥ 20% | 9.0 |
| Good | 10–20% | 7.0 |
| Modest | 0–10% | 5.0 |
| Weak | < 0% | 3.0 |

Component score = average of available sub-scores. Missing inputs are noted in the rationale.

### Profitability Score

| Metric | Strong | Moderate | Below moderate |
|--------|--------|----------|----------------|
| ROE | ≥ 18% → 9.0 | ≥ 12% → 6.5 | < 12% → 4.0 |
| ROCE | ≥ 15% → 9.0 | ≥ 10% → 6.5 | < 10% → 4.0 |
| Operating margin | ≥ 15% → 9.0 | ≥ 8% → 6.5 | < 8% → 4.0 |
| Net margin | ≥ 10% → 9.0 | ≥ 5% → 6.5 | < 5% → 4.0 |

### Balance Sheet Score

| Metric | Band | Sub-score |
|--------|------|-----------|
| Debt / Equity | < 0.5 | 9.0 (strong) |
| Debt / Equity | 0.5–1.0 | 6.5 (moderate) |
| Debt / Equity | > 1.0 | 3.5 (stretched) |
| Interest coverage | ≥ 5× | 8.5 (comfortable) |
| Interest coverage | 2.5–5× | 6.0 (adequate) |
| Interest coverage | < 2.5× | 3.5 (thin) |

**Financial sector / banks:** D/E is skipped (not meaningful). Score is based on interest coverage when available, or a neutral 5.0 with an explanatory rationale.

### Cash Flow Quality Score

| Metric | Band | Sub-score |
|--------|------|-----------|
| CFO / PAT | ≥ 1.0 | 8.5 (healthy) |
| CFO / PAT | 0.7–1.0 | 6.0 (moderate) |
| CFO / PAT | < 0.7 | 3.5 (earnings quality concern) |
| Free cash flow | Positive | 8.0 |
| Free cash flow | Negative | 4.0 |

### Valuation Comfort Score

Lower relative valuation = higher comfort (not a recommendation).

**When 5-year price-derived historical P/E or P/B averages are available:**

| Current vs own average | Sub-score |
|------------------------|-----------|
| ≤ 85% of average (discount) | 8.0–8.5 |
| 85–115% (near average) | 6.0 |
| > 115% (premium) | 4.0 |

**Absolute fallback bands (when history unavailable):**

| P/E | Sub-score |
|-----|-----------|
| ≤ 15 | 8.5 |
| 15–25 | 6.5 |
| 25–40 | 5.0 |
| > 40 | 3.5 |

| P/B | Sub-score |
|-----|-----------|
| ≤ 2 | 8.0 |
| 2–4 | 6.5 |
| 4–8 | 5.0 |
| > 8 | 3.5 |

### News Sentiment Score

Keyword heuristic (not NLP). Counts positive vs negative headline keywords, maps net sentiment to 0–10:

```
score = ((positive − negative) / total + 1) / 2 × 10
```

Positive keywords include: profit rises, beats estimates, order win, expansion, dividend, upgrade, growth, record, bonus, buyback.

Negative keywords include: loss, falls, decline, fraud, probe, debt, downgrade, resignation, weak, miss, penalty, fine, default.

### Overall summary

`overall_summary()` returns all six component scores separately. **No blended verdict score** is produced — transparency is prioritised over a single number.

## Disclaimer

This tool is an educational research assistant. It does not provide investment advice, buy/sell recommendations, or price targets. All classifications (Core / Satellite / Watchlist / Avoid) are analytical buckets based on limited public data, not portfolio instructions.

## Project structure

```
.
├── app.py
├── requirements.txt
├── .env.example
├── README.md
└── modules/
    ├── calculations.py      # pure-Python financial metrics
    ├── scoring.py           # transparent rule-based scores
    ├── sentiment.py         # keyword headline sentiment
    ├── data_fetch.py        # yfinance + Google News RSS
    ├── explain_rulebased.py # deterministic memo fallback
    └── ai_synthesis.py      # Gemini synthesis only
```
