"""PDF report generator using ReportLab for Paper2Project Final Report export."""
from __future__ import annotations

import io
from typing import Any
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import (
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)


def _p(text: Any, style: ParagraphStyle) -> Paragraph:
    return Paragraph(escape(str(text or "")).replace("\n", "<br/>"), style)


def build_pdf_report(analysis: dict[str, Any]) -> bytes:
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=1.8 * cm,
        leftMargin=1.8 * cm,
        topMargin=1.8 * cm,
        bottomMargin=1.8 * cm,
        title=f"Paper2Project Report - {analysis.get('title', 'Research Idea')}",
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "DocTitle",
        parent=styles["Heading1"],
        fontSize=18,
        textColor=colors.HexColor("#0f172a"),
        spaceAfter=6,
    )
    h2_style = ParagraphStyle(
        "H2",
        parent=styles["Heading2"],
        fontSize=13,
        textColor=colors.HexColor("#1e3a8a"),
        spaceBefore=12,
        spaceAfter=6,
    )
    body_style = ParagraphStyle(
        "Body",
        parent=styles["BodyText"],
        fontSize=9.5,
        leading=13,
        textColor=colors.HexColor("#1e293b"),
        spaceAfter=4,
    )
    small_style = ParagraphStyle(
        "Small",
        parent=styles["BodyText"],
        fontSize=8,
        leading=10.5,
        textColor=colors.HexColor("#475569"),
    )

    story: list[Any] = []
    story.append(_p("Paper2Project: Research Novelty & Implementation Report", title_style))
    story.append(
        _p(
            f"Title: {analysis.get('title', 'Untitled')}  |  Analysis ID: {analysis.get('analysis_id', '')}  |  Created: {str(analysis.get('created_at', ''))[:19]}",
            small_style,
        )
    )
    story.append(Spacer(1, 0.3 * cm))

    # Original Idea
    story.append(_p("1. Research Idea Input", h2_style))
    story.append(_p(analysis.get("idea_text", ""), body_style))

    # Stage 1
    dec = analysis.get("decomposition") or {}
    story.append(_p("2. Stage 1 — Structured Idea Decomposition", h2_style))
    for label, key in [
        ("Problem Statement (P)", "problem_statement"),
        ("Objectives (O)", "objectives"),
        ("Methodology (M)", "methodology"),
        ("Technical Concepts (T)", "technical_concepts"),
        ("Implementation Features (F)", "implementation_features"),
    ]:
        story.append(_p(f"{label}: {dec.get(key, '')}", body_style))
    story.append(
        _p(f"Mode: {dec.get('generation_mode', '')} ({dec.get('model_used', '')}) | Domain: {dec.get('domain_estimate', '')}", small_style)
    )

    # Stage 2 & 3
    anc = analysis.get("anchor_exploration") or {}
    ret = analysis.get("retrieval") or {}
    ranked = anc.get("final_ranked_papers") or ret.get("top_papers") or []
    story.append(_p("3. Stages 2 & 3 — Literature Retrieval & Anchor Exploration", h2_style))
    story.append(
        _p(
            f"Corpus searched: {ret.get('corpus_size_searched', 0)} papers | alpha={ret.get('alpha', 0.65)} | "
            f"Anchors: {len(anc.get('anchor_papers') or [])} | Discovered 1-hop papers: {len(anc.get('discovered_papers') or [])} | "
            f"Co-citation pairs: {anc.get('cocitation_pairs_count', 0)}",
            small_style,
        )
    )
    if ranked:
        tbl_data = [["#", "Title", "Year", "Cites", "S_sem", "S_cit", "Final", "Origin"]]
        for idx, p in enumerate(ranked[:10], 1):
            tbl_data.append(
                [
                    str(idx),
                    _p(str(p.get("title", ""))[:70], small_style),
                    str(p.get("year") or "-"),
                    str(p.get("citation_count") if p.get("citation_count") is not None else "-"),
                    f"{float(p.get('semantic_score', 0)):.2f}",
                    f"{float(p.get('citation_score', 0)):.2f}",
                    f"{float(p.get('final_score', 0)):.2f}",
                    str(p.get("origin", "")).replace("_", " "),
                ]
            )
        tbl = Table(tbl_data, colWidths=[0.6 * cm, 6.9 * cm, 1.1 * cm, 1.2 * cm, 1.3 * cm, 1.3 * cm, 1.3 * cm, 3.0 * cm])
        tbl.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1e3a8a")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONTSIZE", (0, 0), (-1, -1), 7.5),
                    ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#cbd5e1")),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8fafc")]),
                ]
            )
        )
        story.append(Spacer(1, 0.15 * cm))
        story.append(tbl)

    # Stage 4
    nov = analysis.get("novelty_analysis") or {}
    pred = nov.get("prediction") or {}
    feats = nov.get("features") or {}
    story.append(_p("4. Stage 4 — ML Novelty Prediction & Component Analysis", h2_style))
    story.append(
        _p(
            f"Predicted Class: {pred.get('predicted_label', 'N/A')} | Calibrated Score: {pred.get('novelty_score', 'N/A')}/100 | "
            f"Model: {pred.get('model_name', 'N/A')} | Citation Density: {float(feats.get('citation_density', 0)):.1f}",
            body_style,
        )
    )
    comps = nov.get("component_similarities") or []
    if comps:
        cdata = [["Component", "Max Sim", "Mean Sim", "Novelty Signal (1-Max)", "Closest Paper"]]
        for c in comps:
            cdata.append(
                [
                    f"{c.get('label', '')} ({c.get('component', '')})",
                    f"{float(c.get('max_similarity', 0)):.3f}",
                    f"{float(c.get('mean_similarity', 0)):.3f}",
                    f"{float(c.get('novelty_signal', 0)):.3f}",
                    _p(str(c.get("closest_paper_title", ""))[:55], small_style),
                ]
            )
        ctbl = Table(cdata, colWidths=[3.8 * cm, 1.6 * cm, 1.6 * cm, 2.7 * cm, 7.0 * cm])
        ctbl.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0f766e")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONTSIZE", (0, 0), (-1, -1), 7.5),
                    ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#cbd5e1")),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ]
            )
        )
        story.append(ctbl)

    gaps = nov.get("research_gaps") or []
    if gaps:
        story.append(_p("Identified Research Gaps:", ParagraphStyle("Sub", parent=body_style, fontName="Helvetica-Bold")))
        for g in gaps:
            story.append(_p(f"• [{str(g.get('severity', '')).upper()}] {g.get('component', '')}: {g.get('description', '')}", body_style))

    # Stage 5
    rm = analysis.get("roadmap") or {}
    story.append(_p("5. Stage 5 — Implementation Roadmap", h2_style))
    story.append(_p(f"Research Gap Analysis: {rm.get('research_gap_analysis', '')}", body_style))
    story.append(_p(f"Suggested Approach: {rm.get('suggested_approach', '')}", body_style))

    stages = rm.get("development_stages") or []
    for st in stages:
        story.append(_p(f"{st.get('stage', '')} ({st.get('duration', '')})", ParagraphStyle("St", parent=body_style, fontName="Helvetica-Bold")))
        for t in (st.get("tasks") or []):
            story.append(_p(f"  - {t}", body_style))
        if st.get("deliverable"):
            story.append(_p(f"  Deliverable: {st.get('deliverable')}", small_style))

    outcomes = rm.get("expected_outcomes") or []
    if outcomes:
        story.append(_p("Expected Outcomes:", ParagraphStyle("Out", parent=body_style, fontName="Helvetica-Bold")))
        for o in outcomes:
            story.append(_p(f"• {o}", body_style))

    story.append(Spacer(1, 0.3 * cm))
    story.append(
        _p(
            "Note: This report estimates relative research novelty against retrieved scholarly literature "
            "and a supervised ML benchmark. It does not prove absolute scientific novelty.",
            small_style,
        )
    )

    doc.build(story)
    return buffer.getvalue()
