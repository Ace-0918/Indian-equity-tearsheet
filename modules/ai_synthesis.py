"""
Gemini-powered synthesis wrapper — narrative only, never computes numbers.

Raises on missing API key or API failure so app.py can fall back to rule-based memo.
"""

from __future__ import annotations

import json
import os
from typing import Any, Dict

from dotenv import load_dotenv

load_dotenv()

GEMINI_MODEL = "gemini-2.5-flash"

SYSTEM_INSTRUCTIONS = """You are an investment research assistant writing an analyst-style tear sheet memo.

CRITICAL RULES:
- You are given metrics and headlines that are ALREADY CALCULATED. Do NOT compute, re-derive, or alter any number.
- Do NOT invent numbers. If a value is marked "Data not available" or null, say so in that section.
- Do NOT give a direct buy/sell recommendation or price target.
- Explain in clear, simple investment language suitable for an internship audience.
- State that any classification is based only on the limited public data provided.
- Keep it professional and concise — an analyst memo, not marketing.
- Include this disclaimer at the top and bottom: "Educational research assistant, not investment advice."

Your memo MUST contain these sections with these exact headings (use ## markdown):
## Quick verdict
## What the company does
## Growth interpretation
## Profitability interpretation
## Balance sheet interpretation
## Cash flow interpretation
## Valuation interpretation
## News/sentiment interpretation
## Key risks
## What can re-rate the stock
## Final category

For "Final category", assign one of: Core, Satellite, Watchlist, or Avoid.
Explicitly state this is an analytical bucket, NOT a buy/sell call.

Label the memo as "AI-synthesised explanation (Gemini)" at the very top.
"""


def _serialise_payload(payload: dict) -> str:
    """Convert payload to a readable JSON block for the prompt."""

    def _default(obj):
        try:
            import pandas as pd
            if isinstance(obj, pd.DataFrame):
                return f"<DataFrame {obj.shape[0]} rows x {obj.shape[1]} cols — not included>"
        except ImportError:
            pass
        return str(obj)

    clean = {
        "snapshot": {k: v for k, v in (payload.get("snapshot") or {}).items() if k != "raw_info"},
        "metrics": payload.get("metrics"),
        "scores": payload.get("scores"),
        "sentiment": {
            k: v for k, v in (payload.get("sentiment") or {}).items() if k != "labels"
        },
        "headlines": payload.get("headlines"),
        "headline_labels": (payload.get("sentiment") or {}).get("labels"),
    }
    return json.dumps(clean, indent=2, default=_default)


class GeminiSynthesisError(Exception):
    """Raised when Gemini synthesis cannot complete."""


def generate_memo(payload: dict) -> str:
    """
    Generate an AI-synthesised tear sheet memo from pre-computed data.

    Raises GeminiSynthesisError if API key is missing or the call fails.
    """
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        raise GeminiSynthesisError("GEMINI_API_KEY not set")

    try:
        import google.generativeai as genai

        genai.configure(api_key=api_key)
        model = genai.GenerativeModel(
            model_name=GEMINI_MODEL,
            system_instruction=SYSTEM_INSTRUCTIONS,
        )

        data_block = _serialise_payload(payload)
        prompt = (
            "Using ONLY the data below, write the tear sheet memo.\n"
            "Remember: do not compute or change any numbers.\n\n"
            f"```json\n{data_block}\n```"
        )

        response = model.generate_content(prompt)
        text = response.text if response and hasattr(response, "text") else None
        if not text or not text.strip():
            raise GeminiSynthesisError("Empty response from Gemini")

        return text.strip()

    except GeminiSynthesisError:
        raise
    except Exception as exc:
        raise GeminiSynthesisError(str(exc)) from exc


GROWTH_COMMENTARY_INSTRUCTIONS = """You are an investment research assistant writing growth and scalability commentary.

CRITICAL RULES:
- Use ONLY the metrics, company info, moat assessment, valuation scenarios, and headlines provided.
- Do NOT compute, re-derive, or alter any number.
- Do NOT invent market share, management claims, or competitive positions.
- If data is not available, state what should be checked manually in annual reports.
- Do NOT give buy/sell recommendations or price targets.
- Use professional but simple language suitable for an internship audience.
- Include disclaimer: "Educational research assistant, not investment advice."

Your commentary MUST use these exact section headings (## markdown):
## Is the company scalable?
## Asset-light vs capital-intensive growth
## Room for margin expansion
## Possible growth drivers
## What could slow growth
## News and sector sentiment impact
## What would make the stock re-rate
## What would weaken the thesis

Label the output as "AI-synthesised growth commentary (Gemini)" at the top.
Do NOT include content that belongs only in the main tear sheet memo.
"""


def _serialise_growth_payload(payload: dict, moat: dict, valuation: dict) -> str:
    clean = {
        "snapshot": {k: v for k, v in (payload.get("snapshot") or {}).items() if k != "raw_info"},
        "metrics": payload.get("metrics"),
        "scores": payload.get("scores"),
        "sentiment_summary": {
            k: v
            for k, v in (payload.get("sentiment") or {}).items()
            if k != "labels"
        },
        "moat_assessment": moat,
        "valuation_scenarios": {
            k: v for k, v in (valuation or {}).items() if k != "scenarios"
        },
        "valuation_scenario_rows": valuation.get("scenarios") if valuation else [],
    }
    return json.dumps(clean, indent=2, default=str)


def generate_growth_commentary(payload: dict, moat: dict, valuation: dict) -> str:
    """
    AI-synthesised future growth & scalability commentary.

    Raises GeminiSynthesisError if API key is missing or the call fails.
    """
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        raise GeminiSynthesisError("GEMINI_API_KEY not set")

    try:
        import google.generativeai as genai

        genai.configure(api_key=api_key)
        model = genai.GenerativeModel(
            model_name=GEMINI_MODEL,
            system_instruction=GROWTH_COMMENTARY_INSTRUCTIONS,
        )
        data_block = _serialise_growth_payload(payload, moat, valuation)
        prompt = (
            "Using ONLY the data below, write the growth & scalability commentary.\n"
            "Do not compute or change any numbers.\n\n"
            f"```json\n{data_block}\n```"
        )
        response = model.generate_content(prompt)
        text = response.text if response and hasattr(response, "text") else None
        if not text or not text.strip():
            raise GeminiSynthesisError("Empty response from Gemini")
        return text.strip()
    except GeminiSynthesisError:
        raise
    except Exception as exc:
        raise GeminiSynthesisError(str(exc)) from exc
