"""
PDF report generation for vulnerability assessment results.
"""
from io import BytesIO
from html import escape
from typing import Dict, Iterable

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle


def build_assessment_pdf(result: Dict) -> BytesIO:
    """Create a PDF security assessment report and return it as an in-memory stream."""
    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=0.55 * inch,
        leftMargin=0.55 * inch,
        topMargin=0.55 * inch,
        bottomMargin=0.55 * inch,
    )
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(name="Small", parent=styles["BodyText"], fontSize=8, leading=10))
    story = []

    assessment = result.get("assessment", {}) or {}
    story.append(Paragraph("AI-Powered Vulnerability Assessment Report", styles["Title"]))
    story.append(Spacer(1, 8))
    story.append(Paragraph(f"Assessment ID: {escape(str(result.get('assessment_id', 'N/A')))}", styles["BodyText"]))
    story.append(Paragraph(f"Generated: {escape(str(result.get('timestamp', 'N/A')))}", styles["BodyText"]))
    story.append(Paragraph(f"Status: {escape(str(result.get('status', 'N/A')))}", styles["BodyText"]))
    story.append(Spacer(1, 12))

    summary = assessment.get("summary") or assessment.get("raw_response") or "No summary available."
    story.append(Paragraph("Executive Summary", styles["Heading2"]))
    story.append(Paragraph(escape(str(summary))[:2500], styles["BodyText"]))
    if assessment.get("fallback_mode"):
        warning = assessment.get("fallback_warning") or "AI generation fallback was active."
        story.append(Spacer(1, 6))
        story.append(Paragraph(escape(str(warning)), styles["BodyText"]))
    story.append(Spacer(1, 10))

    vulns = assessment.get("vulnerabilities") or []
    story.append(Paragraph("Findings", styles["Heading2"]))
    if vulns:
        table_data = [["Name", "Severity", "CVSS", "Affected Components"]]
        for vuln in vulns:
            table_data.append([
                _para(vuln.get("name", "Finding"), styles["Small"]),
                _para(vuln.get("severity", "INFO"), styles["Small"]),
                _para(vuln.get("cvss_score", "0.0"), styles["Small"]),
                _para(", ".join(vuln.get("affected_components", [])) or "N/A", styles["Small"]),
            ])
        table = Table(table_data, colWidths=[2.0 * inch, 0.85 * inch, 0.55 * inch, 2.2 * inch])
        table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1f2937")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("GRID", (0, 0), (-1, -1), 0.25, colors.grey),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ]))
        story.append(table)
        story.append(Spacer(1, 10))
        for vuln in vulns:
            story.append(Paragraph(escape(str(vuln.get("name", "Finding"))), styles["Heading3"]))
            story.append(Paragraph(escape(str(vuln.get("description", "No description."))), styles["BodyText"]))
            story.append(Paragraph("Remediation", styles["Heading4"]))
            for step in _iter_steps(vuln.get("remediation_steps", [])):
                story.append(Paragraph(escape(step), styles["BodyText"]))
            story.append(Spacer(1, 6))
    else:
        story.append(Paragraph("No explicit vulnerabilities were identified in the response.", styles["BodyText"]))

    citations = assessment.get("citations") or []
    retrieved_chunks = assessment.get("retrieved_chunks") or []
    if retrieved_chunks:
        story.append(Paragraph("Retrieved Raw Chunks", styles["Heading2"]))
        for chunk in retrieved_chunks[:5]:
            heading = (
                f"{chunk.get('document', 'Unknown')}, page {chunk.get('page', 'N/A')}, "
                f"chunk {chunk.get('chunk', 'N/A')}"
            )
            story.append(Paragraph(escape(heading), styles["Heading4"]))
            story.append(Paragraph(escape(str(chunk.get("text", ""))[:1400]), styles["Small"]))
            story.append(Spacer(1, 4))

    if citations:
        story.append(Paragraph("Citations", styles["Heading2"]))
        for citation in citations[:20]:
            story.append(Paragraph(escape(_format_citation(citation)), styles["Small"]))

    doc.build(story)
    buffer.seek(0)
    return buffer


def _para(value, style):
    return Paragraph(escape(str(value)), style)


def _iter_steps(steps: Iterable) -> Iterable[str]:
    for item in steps:
        if isinstance(item, dict):
            prefix = f"{item.get('step')}. " if item.get("step") is not None else ""
            citation = f" ({item.get('citation')})" if item.get("citation") else ""
            yield f"{prefix}{item.get('action', '')}{citation}"
        else:
            yield str(item)


def _format_citation(citation: Dict) -> str:
    document = citation.get("document", "Unknown document")
    page = citation.get("page", "N/A")
    excerpt = citation.get("excerpt", "")
    return f"{document}, page {page}: {excerpt}"
