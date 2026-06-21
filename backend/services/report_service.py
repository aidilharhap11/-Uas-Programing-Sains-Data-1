"""
report_service.py — REVISI 45

Generates a PROFESSIONAL, multi-section PDF EDA report (Executive Report /
Business Intelligence style) using reportlab, with charts rendered via
matplotlib (Agg backend). All narrative, section structure, chart selection
and automatic interpretations come from `report_content`, so the downloadable
PDF and the in-app Report Preview are always identical.

Structure: Cover Page · Executive Summary · Dataset Overview · Data Quality ·
Missing Value · Duplicate · Outlier · Descriptive Statistics · Numerical ·
Categorical · Correlation · Visualization Insights (chart + interpretation) ·
Key Findings · Recommendations · Final Conclusion.
"""

import io
import datetime

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import cm
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Image, PageBreak,
)

from backend.services import report_content as rc

PRIMARY = colors.HexColor("#3b82f6")
INDIGO = colors.HexColor("#6366f1")
DARK = colors.HexColor("#1e293b")
SLATE = colors.HexColor("#334155")
MUTED = colors.HexColor("#64748b")
LIGHT = colors.HexColor("#f1f5f9")
BORDER = colors.HexColor("#e2e8f0")


def _styles():
    ss = getSampleStyleSheet()
    ss.add(ParagraphStyle("CoverTitle", parent=ss["Title"], fontSize=30,
                          textColor=DARK, spaceAfter=6, leading=34))
    ss.add(ParagraphStyle("CoverSub", parent=ss["Normal"], fontSize=13,
                          textColor=MUTED, alignment=TA_CENTER, spaceAfter=4))
    ss.add(ParagraphStyle("CoverMeta", parent=ss["Normal"], fontSize=10,
                          textColor=SLATE, alignment=TA_CENTER, leading=16))
    ss.add(ParagraphStyle("H2", parent=ss["Heading2"], fontSize=15,
                          textColor=PRIMARY, spaceBefore=16, spaceAfter=8))
    ss.add(ParagraphStyle("H3", parent=ss["Heading3"], fontSize=11.5,
                          textColor=INDIGO, spaceBefore=8, spaceAfter=4))
    ss.add(ParagraphStyle("Body", parent=ss["Normal"], fontSize=10,
                          leading=15, textColor=SLATE, alignment=TA_JUSTIFY,
                          spaceAfter=6))
    ss.add(ParagraphStyle("RepBullet", parent=ss["Normal"], fontSize=10,
                          leading=15, textColor=SLATE, leftIndent=10, spaceAfter=3))
    ss.add(ParagraphStyle("Caption", parent=ss["Normal"], fontSize=9.5,
                          textColor=MUTED, spaceBefore=4, spaceAfter=2))
    ss.add(ParagraphStyle("Interp", parent=ss["Normal"], fontSize=9.5,
                          leading=14, textColor=SLATE, alignment=TA_JUSTIFY,
                          leftIndent=8, borderColor=BORDER, spaceAfter=10))
    ss.add(ParagraphStyle("VizField", parent=ss["Normal"], fontSize=9,
                          leading=13, textColor=SLATE, alignment=TA_JUSTIFY,
                          leftIndent=6, spaceAfter=3))
    ss.add(ParagraphStyle("VizTitle", parent=ss["Heading3"], fontSize=11.5,
                          textColor=INDIGO, spaceBefore=10, spaceAfter=5))
    return ss


def _fig_to_image(fig, width=16 * cm):
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=125, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    buf.seek(0)
    ratio = fig.get_figheight() / fig.get_figwidth()
    return Image(buf, width=width, height=width * ratio)


def _info_table(info, cls):
    rows = [
        ["Dataset", info.get("filename", "-")],
        ["Format", info.get("filetype", "-")],
        ["Baris", f"{info.get('rows', 0):,}"],
        ["Kolom", info.get("columns", 0)],
        ["Kolom Numerik", info.get("numeric_cols", 0)],
        ["Kolom Kategorikal", info.get("categorical_cols", 0)],
        ["Kolom Identitas (dikecualikan)", len(cls["identifiers"])],
        ["Nilai Hilang", f"{info.get('missing', 0):,}"],
        ["Baris Duplikat", info.get("duplicates", 0)],
        ["Kolom Waktu", "Ya" if info.get("has_datetime") else "Tidak"],
    ]
    t = Table(rows, colWidths=[7 * cm, 9 * cm])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (0, -1), LIGHT),
        ("TEXTCOLOR", (0, 0), (0, -1), DARK),
        ("TEXTCOLOR", (1, 0), (1, -1), SLATE),
        ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("GRID", (0, 0), (-1, -1), 0.5, BORDER),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ("LEFTPADDING", (0, 0), (-1, -1), 8),
    ]))
    return t


def _stats_table(header, rows):
    data = [header] + rows
    t = Table(data, repeatRows=1)
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), PRIMARY),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 7.5),
        ("TEXTCOLOR", (0, 1), (-1, -1), SLATE),
        ("GRID", (0, 0), (-1, -1), 0.4, BORDER),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT]),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    return t


def _header_footer(canvas, doc):
    canvas.saveState()
    w, h = A4
    # top accent bar (skip cover page)
    if doc.page > 1:
        canvas.setFillColor(PRIMARY)
        canvas.rect(0, h - 0.35 * cm, w, 0.35 * cm, stroke=0, fill=1)
        canvas.setFont("Helvetica", 8)
        canvas.setFillColor(MUTED)
        canvas.drawString(2 * cm, h - 1.0 * cm, "Auto EDA Insight — Data Analytics Report")
    # footer
    canvas.setFont("Helvetica", 8)
    canvas.setFillColor(MUTED)
    canvas.drawString(2 * cm, 1.1 * cm, "Auto EDA Insight Dashboard")
    canvas.drawRightString(w - 2 * cm, 1.1 * cm, f"Halaman {doc.page}")
    canvas.setStrokeColor(BORDER)
    canvas.line(2 * cm, 1.4 * cm, w - 2 * cm, 1.4 * cm)
    canvas.restoreState()


def generate_pdf(df, analysis, output_path, author="Auto EDA Insight"):
    info = analysis["dataset_info"]
    cls = rc.classify_columns(df)
    ss = _styles()
    score, grade = rc._quality(info, rc._filter_stats(
        analysis.get("numerical_stats"), cls["identifiers"]), df)

    doc = SimpleDocTemplate(output_path, pagesize=A4,
                            topMargin=2.2 * cm, bottomMargin=2 * cm,
                            leftMargin=2 * cm, rightMargin=2 * cm,
                            title="Auto EDA Insight Report")
    flow = []

    # ---------------- COVER PAGE ----------------
    flow.append(Spacer(1, 3.2 * cm))
    flow.append(Paragraph("BUSINESS ANALYTICS REPORT", ss["CoverSub"]))
    flow.append(Spacer(1, 0.3 * cm))
    flow.append(Paragraph("Auto EDA Insight Report", ss["CoverTitle"]))
    flow.append(Spacer(1, 0.3 * cm))
    flow.append(Paragraph("Exploratory Data Analysis Report &middot; Executive Edition",
                          ss["CoverSub"]))
    flow.append(Spacer(1, 0.7 * cm))

    # Quality score badge (single-cell table acts as a pill)
    badge = Table([[f"Data Quality Score:  {score}/100  —  {grade}"]],
                  colWidths=[10 * cm])
    badge.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), PRIMARY),
        ("TEXTCOLOR", (0, 0), (-1, -1), colors.white),
        ("FONTNAME", (0, 0), (-1, -1), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 11),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("TOPPADDING", (0, 0), (-1, -1), 8),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
    ]))
    flow.append(badge)
    flow.append(Spacer(1, 1.0 * cm))

    cover_meta = Table([
        ["Dataset", info.get("filename", "-")],
        ["Jumlah Baris", f"{info.get('rows', 0):,}"],
        ["Jumlah Kolom", f"{info.get('columns', 0)}"],
        ["Quality Score", f"{score}/100 ({grade})"],
        ["Disusun oleh", author],
        ["Tanggal", datetime.date.today().strftime("%d %B %Y")],
    ], colWidths=[4.5 * cm, 9 * cm])
    cover_meta.setStyle(TableStyle([
        ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
        ("TEXTCOLOR", (0, 0), (0, -1), PRIMARY),
        ("TEXTCOLOR", (1, 0), (1, -1), SLATE),
        ("FONTSIZE", (0, 0), (-1, -1), 11),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ("LINEBELOW", (0, 0), (-1, -2), 0.4, BORDER),
        ("ALIGN", (0, 0), (0, -1), "RIGHT"),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
    ]))
    flow.append(cover_meta)
    flow.append(Spacer(1, 0.8 * cm))

    # Report summary block (matches the Preview cover)
    flow.append(Paragraph("RINGKASAN LAPORAN", ss["H3"]))
    flow.append(Paragraph(rc.cover_summary(df, analysis), ss["Body"]))
    flow.append(PageBreak())

    # ---------------- BODY SECTIONS ----------------
    sections = rc.build_sections(df, analysis)
    charts = rc.build_charts(df)
    header, rows = rc.numeric_stats_table(df, analysis.get("numerical_stats"))

    for sec in sections:
        flow.append(Paragraph(f"{sec['num']}. {sec['title']}", ss["H2"]))

        if sec["key"] == "dataset_overview":
            flow.append(_info_table(info, cls))
            flow.append(Spacer(1, 0.3 * cm))

        # bullet-style for list-like sections
        if sec["key"] in ("key_findings", "recommendations"):
            for p in sec["paragraphs"]:
                flow.append(Paragraph(f"&bull;&nbsp; {p}", ss["RepBullet"]))
        else:
            for p in sec["paragraphs"]:
                flow.append(Paragraph(p, ss["Body"]))

        if sec["key"] == "descriptive" and rows:
            flow.append(Spacer(1, 0.2 * cm))
            flow.append(_stats_table(header, rows))

        # Visualization Insights — driven by the always-present "visualization"
        # section so charts are NEVER dropped regardless of dataset shape.
        if sec["key"] == "visualization":
            if charts:
                flow.append(Spacer(1, 0.15 * cm))
                for idx, ch in enumerate(charts):
                    cap = ch.get("title") or ch.get("caption", "")
                    flow.append(Paragraph(f"Gambar {idx + 1}. {cap}", ss["VizTitle"]))
                    flow.append(_fig_to_image(ch["fig"], width=16.5 * cm))
                    if ch.get("tujuan"):
                        flow.append(Paragraph(f"<b>Tujuan Analisis:</b> {ch['tujuan']}", ss["VizField"]))
                    if ch.get("insight"):
                        flow.append(Paragraph(f"<b>Insight Utama:</b> {ch['insight']}", ss["VizField"]))
                    if ch.get("temuan"):
                        flow.append(Paragraph(f"<b>Temuan Penting:</b> {ch['temuan']}", ss["VizField"]))
                    interp = ch.get("interpretasi") or ch.get("interp", "")
                    if interp:
                        flow.append(Paragraph(f"<b>Interpretasi Otomatis:</b> {interp}", ss["VizField"]))
                    if ch.get("kesimpulan"):
                        flow.append(Paragraph(f"<b>Kesimpulan:</b> {ch['kesimpulan']}", ss["Interp"]))
                    if idx % 2 == 1:
                        flow.append(PageBreak())
            flow.append(PageBreak())

    flow.append(Spacer(1, 0.6 * cm))
    flow.append(Paragraph(
        f"<font size=8 color='#94a3b8'>Laporan ini dihasilkan secara otomatis "
        f"oleh Auto EDA Insight Dashboard — {author}.</font>", ss["Body"]))

    doc.build(flow, onFirstPage=_header_footer, onLaterPages=_header_footer)
    return output_path
