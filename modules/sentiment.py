"""
Keyword-based headline sentiment classification.

Simple, explainable heuristic — not NLP. Used for transparency in research notes.
"""

from __future__ import annotations

POSITIVE_KEYWORDS = [
    "profit rises",
    "beats estimates",
    "order win",
    "expansion",
    "dividend",
    "upgrade",
    "growth",
    "record",
    "bonus",
    "buyback",
    "profit up",
    "profit surge",
    "wins contract",
    "raises guidance",
    "strong results",
]

NEGATIVE_KEYWORDS = [
    "loss",
    "falls",
    "decline",
    "fraud",
    "probe",
    "debt",
    "downgrade",
    "resignation",
    "weak",
    "miss",
    "penalty",
    "fine",
    "default",
    "profit falls",
    "profit drop",
    "investigation",
    "lawsuit",
    "cuts guidance",
]


def classify_headline(title: str) -> str:
    """
    Classify a headline as 'positive', 'negative', or 'neutral'.

    Case-insensitive keyword match. Negative keywords take precedence when
    both positive and negative keywords appear.
    """
    if not title or not isinstance(title, str):
        return "neutral"

    lower = title.lower()

    for kw in NEGATIVE_KEYWORDS:
        if kw in lower:
            return "negative"

    for kw in POSITIVE_KEYWORDS:
        if kw in lower:
            return "positive"

    return "neutral"


def score_headlines(headlines: list) -> dict:
    """
    Score a list of headline dicts (each must have a 'title' key).

    Returns:
        positive_count, negative_count, neutral_count,
        sentiment_score (/10), labels (list of {title, label})
    """
    labels = []
    positive = negative = neutral = 0

    for item in headlines or []:
        title = item.get("title", "") if isinstance(item, dict) else str(item)
        label = classify_headline(title)
        labels.append({"title": title, "label": label})
        if label == "positive":
            positive += 1
        elif label == "negative":
            negative += 1
        else:
            neutral += 1

    total = positive + negative + neutral
    if total == 0:
        sentiment_score = None
    else:
        # Map net sentiment to 0–10: all positive → 10, all negative → 0
        net = (positive - negative) / total
        sentiment_score = round((net + 1) / 2 * 10, 1)

    return {
        "positive_count": positive,
        "negative_count": negative,
        "neutral_count": neutral,
        "sentiment_score": sentiment_score,
        "labels": labels,
    }
