"""
Plotly presentation charts — no calculations, display only.
"""

from __future__ import annotations

from typing import List, Optional

import plotly.graph_objects as go
from plotly.subplots import make_subplots


def _ring_color(score: Optional[float]) -> str:
    if score is None:
        return "#95a5a6"
    if score >= 8:
        return "#1a5c3a"
    if score >= 6:
        return "#2e86ab"
    if score >= 4:
        return "#d4a017"
    return "#b85450"


def plot_score_rings(summary: list) -> Optional[go.Figure]:
    """Circular score rings for six component scores."""
    if not summary:
        return None
    n = len(summary)
    fig = make_subplots(
        rows=1,
        cols=n,
        specs=[[{"type": "indicator"}] * n],
        subplot_titles=[s["name"] for s in summary],
    )
    for i, item in enumerate(summary, start=1):
        sc = item.get("score")
        val = float(sc) if sc is not None else 0.0
        fig.add_trace(
            go.Indicator(
                mode="gauge+number",
                value=val,
                number={"suffix": "/10", "font": {"size": 22}},
                title={"text": ""},
                gauge={
                    "axis": {"range": [0, 10], "tickwidth": 1},
                    "bar": {"color": _ring_color(sc)},
                    "bgcolor": "white",
                    "borderwidth": 0,
                    "steps": [
                        {"range": [0, 4], "color": "#f8f0f0"},
                        {"range": [4, 6], "color": "#faf6eb"},
                        {"range": [6, 8], "color": "#eef5f8"},
                        {"range": [8, 10], "color": "#edf5f0"},
                    ],
                },
            ),
            row=1,
            col=i,
        )
    fig.update_layout(height=200, margin=dict(t=40, b=10, l=20, r=20), paper_bgcolor="rgba(0,0,0,0)")
    return fig


def plot_moat_radar(moat_types: list, radar_scores: dict) -> Optional[go.Figure]:
    """Spider chart for moat dimensions scored 0–3."""
    if not moat_types or not radar_scores:
        return None
    values = [radar_scores.get(t, 0) for t in moat_types]
    if all(v == 0 for v in values):
        return None
    labels = [t.replace(" advantage", "").replace("/license", "") for t in moat_types]
    fig = go.Figure()
    fig.add_trace(go.Scatterpolar(
        r=values + [values[0]],
        theta=labels + [labels[0]],
        fill="toself",
        fillcolor="rgba(46, 134, 171, 0.15)",
        line=dict(color="#2e86ab", width=2),
        name="Moat evidence",
    ))
    fig.update_layout(
        polar=dict(radialaxis=dict(visible=True, range=[0, 3], tickvals=[0, 1, 2, 3])),
        showlegend=False,
        height=380,
        margin=dict(t=30, b=30, l=60, r=60),
        paper_bgcolor="rgba(0,0,0,0)",
    )
    return fig


def plot_valuation_bars(valuation: dict, current_price: Optional[float]) -> Optional[go.Figure]:
    """Bear / Base / Bull implied values with current price reference line."""
    scenarios = valuation.get("scenarios") if valuation else []
    if not scenarios or not valuation.get("computable"):
        return None
    cases, values, colors, labels = [], [], [], []
    color_map = {"Bear": "#c0392b", "Base": "#4682b4", "Bull": "#27ae60"}
    for s in scenarios:
        impl = s.get("implied_value")
        if impl is None:
            continue
        cases.append(s.get("case", ""))
        values.append(impl)
        colors.append(color_map.get(s.get("case", ""), "#4682b4"))
        ud = s.get("upside_downside_pct")
        ud_txt = f"{ud:+.1f}%" if ud is not None else "N/A"
        labels.append(f"₹{impl:,.0f}<br>{ud_txt}")

    if not values:
        return None

    fig = go.Figure(go.Bar(
        x=cases,
        y=values,
        marker_color=colors,
        text=labels,
        textposition="outside",
    ))
    if current_price is not None:
        fig.add_hline(
            y=current_price,
            line_dash="dash",
            line_color="#0f2744",
            annotation_text=f"Current ₹{current_price:,.0f}",
            annotation_position="top right",
        )
    fig.update_layout(
        title="Scenario-Based Implied Values",
        yaxis_title="Implied value (₹)",
        height=360,
        margin=dict(t=50, b=40),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
    )
    return fig
