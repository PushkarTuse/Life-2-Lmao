from __future__ import annotations

from datetime import UTC, datetime
from html import escape
from io import BytesIO
from pathlib import Path
from typing import Any

import pandas as pd
from reportlab.lib import colors
from reportlab.lib.enums import TA_RIGHT
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

PDF_DEFAULT_SHEET = "jobs_final"
PDF_SUPPORTED_SHEETS = {PDF_DEFAULT_SHEET}

PDF_COLUMNS: list[tuple[str, str, float]] = [
    ("Relevance Score", "Score", 16 * mm),
    ("Job Title", "Job Title", 52 * mm),
    ("Company Name", "Company", 32 * mm),
    ("Location", "Location", 28 * mm),
    ("Salary / Expected Pay", "Salary", 26 * mm),
    ("Date Posted", "Posted", 24 * mm),
    ("Apply Link", "Apply Link", 72 * mm),
]

DEFAULT_PDF_PLACEHOLDER = "N/A"
PAGE_TABLE_ROW_LIMIT = 26
DETAILED_DESCRIPTION_LIMIT = 800
DETAILED_URL_LIMIT = 120


def build_jobs_pdf(
    *,
    workbook_path: Path,
    run_id: str,
    request_payload: dict[str, Any],
    completed_at: str | None,
    sheet: str = PDF_DEFAULT_SHEET,
) -> bytes:
    normalized_sheet = normalize_pdf_sheet(sheet)
    if not workbook_path.exists():
        raise FileNotFoundError("Export workbook not found for this run.")

    frame = _read_jobs_sheet(workbook_path, normalized_sheet)
    document_buffer = BytesIO()
    document = SimpleDocTemplate(
        document_buffer,
        pagesize=landscape(A4),
        leftMargin=16 * mm,
        rightMargin=16 * mm,
        topMargin=14 * mm,
        bottomMargin=14 * mm,
        pageCompression=0,
        title="Life\u00b2? Curated Job Listings",
        author="Life\u00b2?",
    )
    styles = _build_styles()
    generated_at = _format_pdf_timestamp(completed_at)

    story = [
        Paragraph("Life\u00b2? Curated Job Listings", styles["title"]),
        Spacer(1, 4 * mm),
        Paragraph(_build_metadata_line(run_id, request_payload, generated_at), styles["meta"]),
        Spacer(1, 3 * mm),
        Paragraph(
            "Phase 1 PDF export contains only the jobs_final sheet. Excel remains the full-fidelity export.",
            styles["hint"],
        ),
        Spacer(1, 5 * mm),
    ]

    if frame.empty:
        story.append(Paragraph("No jobs found in jobs_final.", styles["empty"]))
    else:
        story.extend(_build_jobs_tables(frame, styles))

    document.build(story, onFirstPage=_draw_page_footer, onLaterPages=_draw_page_footer)
    return document_buffer.getvalue()


def build_detailed_jobs_pdf(
    *,
    workbook_path: Path,
    run_id: str,
    request_payload: dict[str, Any],
    completed_at: str | None,
    sheet: str = PDF_DEFAULT_SHEET,
) -> bytes:
    normalized_sheet = normalize_pdf_sheet(sheet)
    if not workbook_path.exists():
        raise FileNotFoundError("Export workbook not found for this run.")

    frame = _read_jobs_sheet(workbook_path, normalized_sheet)
    document_buffer = BytesIO()
    document = SimpleDocTemplate(
        document_buffer,
        pagesize=A4,
        leftMargin=16 * mm,
        rightMargin=16 * mm,
        topMargin=18 * mm,
        bottomMargin=14 * mm,
        pageCompression=0,
        title="Life\u00b2? Detailed Job Listings",
        author="Life\u00b2?",
    )
    styles = _build_detailed_styles()
    generated_at = _format_pdf_timestamp(completed_at)

    story = [
        Paragraph("Life\u00b2? Detailed Job Listings", styles["title"]),
        Spacer(1, 4 * mm),
        Paragraph(_build_metadata_line(run_id, request_payload, generated_at), styles["meta"]),
        Spacer(1, 3 * mm),
        Paragraph(
            "Detailed PDF keeps every jobs_final field in a mobile-readable card layout. Excel remains the full-fidelity workbook.",
            styles["hint"],
        ),
        Spacer(1, 5 * mm),
    ]

    if frame.empty:
        story.append(Paragraph("No jobs found in jobs_final.", styles["empty"]))
    else:
        story.extend(_build_detailed_job_cards(frame, styles))

    document.build(
        story,
        onFirstPage=_draw_detailed_page_chrome,
        onLaterPages=_draw_detailed_page_chrome,
    )
    return document_buffer.getvalue()


def normalize_pdf_sheet(sheet: str | None) -> str:
    candidate = (sheet or PDF_DEFAULT_SHEET).strip() or PDF_DEFAULT_SHEET
    if candidate not in PDF_SUPPORTED_SHEETS:
        raise ValueError("Only jobs_final PDF export is supported in Phase 1.")
    return candidate


def _read_jobs_sheet(workbook_path: Path, sheet: str) -> pd.DataFrame:
    try:
        frame = pd.read_excel(workbook_path, sheet_name=sheet)
    except ValueError as exc:
        raise RuntimeError(f"Could not read sheet '{sheet}' from the export workbook.") from exc
    return frame.fillna("")


def _build_styles() -> dict[str, ParagraphStyle]:
    sample = getSampleStyleSheet()
    return {
        "title": ParagraphStyle(
            "pdf-title",
            parent=sample["Title"],
            fontName="Helvetica-Bold",
            fontSize=18,
            leading=22,
            textColor=colors.HexColor("#111111"),
        ),
        "meta": ParagraphStyle(
            "pdf-meta",
            parent=sample["BodyText"],
            fontName="Helvetica",
            fontSize=9,
            leading=12,
            textColor=colors.HexColor("#333333"),
        ),
        "hint": ParagraphStyle(
            "pdf-hint",
            parent=sample["BodyText"],
            fontName="Helvetica-Oblique",
            fontSize=8.5,
            leading=11,
            textColor=colors.HexColor("#666666"),
        ),
        "cell": ParagraphStyle(
            "pdf-cell",
            parent=sample["BodyText"],
            fontName="Helvetica",
            fontSize=8,
            leading=10,
            textColor=colors.HexColor("#111111"),
        ),
        "cell-right": ParagraphStyle(
            "pdf-cell-right",
            parent=sample["BodyText"],
            fontName="Helvetica",
            fontSize=8,
            leading=10,
            textColor=colors.HexColor("#111111"),
            alignment=TA_RIGHT,
        ),
        "header": ParagraphStyle(
            "pdf-header",
            parent=sample["BodyText"],
            fontName="Helvetica-Bold",
            fontSize=8,
            leading=10,
            textColor=colors.white,
        ),
        "empty": ParagraphStyle(
            "pdf-empty",
            parent=sample["BodyText"],
            fontName="Helvetica-Bold",
            fontSize=12,
            leading=16,
            textColor=colors.HexColor("#222222"),
        ),
        "footer": ParagraphStyle(
            "pdf-footer",
            parent=sample["BodyText"],
            fontName="Helvetica",
            fontSize=8,
            textColor=colors.HexColor("#666666"),
        ),
    }


def _build_detailed_styles() -> dict[str, ParagraphStyle]:
    sample = getSampleStyleSheet()
    return {
        "title": ParagraphStyle(
            "pdf-detailed-title",
            parent=sample["Title"],
            fontName="Helvetica-Bold",
            fontSize=18,
            leading=22,
            textColor=colors.HexColor("#111111"),
        ),
        "meta": ParagraphStyle(
            "pdf-detailed-meta",
            parent=sample["BodyText"],
            fontName="Helvetica",
            fontSize=9,
            leading=12,
            textColor=colors.HexColor("#333333"),
        ),
        "hint": ParagraphStyle(
            "pdf-detailed-hint",
            parent=sample["BodyText"],
            fontName="Helvetica-Oblique",
            fontSize=8.5,
            leading=11,
            textColor=colors.HexColor("#666666"),
        ),
        "eyebrow": ParagraphStyle(
            "pdf-detailed-eyebrow",
            parent=sample["BodyText"],
            fontName="Helvetica-Bold",
            fontSize=8.5,
            leading=11,
            textColor=colors.HexColor("#6B5322"),
        ),
        "card-title": ParagraphStyle(
            "pdf-detailed-card-title",
            parent=sample["Heading2"],
            fontName="Helvetica-Bold",
            fontSize=15,
            leading=18,
            textColor=colors.HexColor("#111111"),
        ),
        "card-company": ParagraphStyle(
            "pdf-detailed-card-company",
            parent=sample["BodyText"],
            fontName="Helvetica",
            fontSize=10,
            leading=13,
            textColor=colors.HexColor("#333333"),
        ),
        "field": ParagraphStyle(
            "pdf-detailed-field",
            parent=sample["BodyText"],
            fontName="Helvetica",
            fontSize=9,
            leading=12,
            textColor=colors.HexColor("#111111"),
        ),
        "field-label": ParagraphStyle(
            "pdf-detailed-field-label",
            parent=sample["BodyText"],
            fontName="Helvetica-Bold",
            fontSize=8.5,
            leading=11,
            textColor=colors.HexColor("#4D4D4D"),
        ),
        "section": ParagraphStyle(
            "pdf-detailed-section",
            parent=sample["BodyText"],
            fontName="Helvetica-Bold",
            fontSize=9,
            leading=12,
            textColor=colors.HexColor("#111111"),
        ),
        "body": ParagraphStyle(
            "pdf-detailed-body",
            parent=sample["BodyText"],
            fontName="Helvetica",
            fontSize=8.5,
            leading=11,
            textColor=colors.HexColor("#222222"),
        ),
        "empty": ParagraphStyle(
            "pdf-detailed-empty",
            parent=sample["BodyText"],
            fontName="Helvetica-Bold",
            fontSize=12,
            leading=16,
            textColor=colors.HexColor("#222222"),
        ),
    }


def _build_metadata_line(run_id: str, request_payload: dict[str, Any], generated_at: str) -> str:
    domain = str(request_payload.get("domain") or "Finance")
    roles = request_payload.get("roles")
    roles_value = ", ".join(str(role) for role in roles) if isinstance(roles, list) and roles else "N/A"
    listing_window = request_payload.get("listing_time_limit_hours")
    try:
        listing_window_value = f"{int(listing_window)}h"
    except (TypeError, ValueError):
        listing_window_value = "24h"
    return (
        f"<b>Run ID:</b> {escape(run_id)}"
        f"&nbsp;&nbsp;&nbsp;<b>Generated:</b> {escape(generated_at)}"
        f"&nbsp;&nbsp;&nbsp;<b>Domain:</b> {escape(domain)}"
        f"&nbsp;&nbsp;&nbsp;<b>Role(s):</b> {escape(roles_value)}"
        f"&nbsp;&nbsp;&nbsp;<b>Window:</b> {escape(listing_window_value)}"
    )


def _build_jobs_tables(frame: pd.DataFrame, styles: dict[str, ParagraphStyle]) -> list[Any]:
    elements: list[Any] = []
    total_rows = len(frame.index)
    chunks = [frame.iloc[start : start + PAGE_TABLE_ROW_LIMIT] for start in range(0, total_rows, PAGE_TABLE_ROW_LIMIT)]
    for chunk_index, chunk in enumerate(chunks):
        table_rows: list[list[Any]] = [_table_header(styles)]
        for _, row in chunk.iterrows():
            table_rows.append(_table_row(row, styles))

        table = Table(
            table_rows,
            colWidths=[column_width for _, _, column_width in PDF_COLUMNS],
            repeatRows=1,
            hAlign="LEFT",
        )
        table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#171717")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#D0D0D0")),
                    ("LINEBELOW", (0, 0), (-1, 0), 0.6, colors.HexColor("#222222")),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("LEFTPADDING", (0, 0), (-1, -1), 5),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 5),
                    ("TOPPADDING", (0, 0), (-1, -1), 4),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F6F6F6")]),
                ]
            )
        )
        elements.append(table)
        if chunk_index != len(chunks) - 1:
            elements.extend([Spacer(1, 4 * mm), PageBreak()])
    return elements


def _build_detailed_job_cards(frame: pd.DataFrame, styles: dict[str, ParagraphStyle]) -> list[Any]:
    elements: list[Any] = []
    rows = frame.to_dict(orient="records")
    total_rows = len(rows)

    for index, row in enumerate(rows, start=1):
        elements.extend(_build_detailed_job_card(row, index=index, total=total_rows, styles=styles))
        if index != total_rows:
            elements.append(PageBreak())
    return elements


def _build_detailed_job_card(
    row: dict[str, Any],
    *,
    index: int,
    total: int,
    styles: dict[str, ParagraphStyle],
) -> list[Any]:
    score_value = _display_value(row, "Relevance Score")
    title_value = _display_value(row, "Job Title")
    company_value = _display_value(row, "Company Name")
    skills_value = _display_value(row, "Skills Matched")
    description_value = _display_value(
        row,
        "Job Description",
        limit=DETAILED_DESCRIPTION_LIMIT,
    )
    apply_link = _display_value(row, "Apply Link")

    card_header = [
        Paragraph(f"Job {index} of {total}  |  Score {escape(score_value)}", styles["eyebrow"]),
        Spacer(1, 2 * mm),
        Paragraph(escape(title_value), styles["card-title"]),
        Spacer(1, 1.5 * mm),
        Paragraph(escape(company_value), styles["card-company"]),
        Spacer(1, 4 * mm),
    ]

    summary_table = Table(
        [
            [_field_cell("Domain", row, "Domain", styles), _field_cell("Role Seed", row, "Role Seed", styles)],
            [_field_cell("Job Type", row, "Job Type", styles), _field_cell("Employment Mode", row, "Employment Mode", styles)],
            [_field_cell("Location", row, "Location", styles), _field_cell("Experience", row, "Experience", styles)],
        ],
        colWidths=[86 * mm, 86 * mm],
        hAlign="LEFT",
    )
    summary_table.setStyle(_card_table_style())

    timeline_table = Table(
        [
            [
                _field_cell("Date Posted", row, "Date Posted", styles),
                _field_cell("Source", row, "Source", styles),
                _field_cell("Scraped At", row, "Scraped At", styles),
            ]
        ],
        colWidths=[58 * mm, 42 * mm, 72 * mm],
        hAlign="LEFT",
    )
    timeline_table.setStyle(_card_table_style())

    salary_table = Table(
        [
            [_field_cell("Salary Raw", row, "Salary Raw", styles), _field_cell("Salary / Expected Pay", row, "Salary / Expected Pay", styles)],
            [_field_cell("Salary Min", row, "Salary Min", styles), _field_cell("Salary Max", row, "Salary Max", styles)],
            [_field_cell("Currency", row, "Currency", styles), _field_cell("Apply Link", {"Apply Link": _shorten_for_display(apply_link, DETAILED_URL_LIMIT)}, "Apply Link", styles)],
        ],
        colWidths=[86 * mm, 86 * mm],
        hAlign="LEFT",
    )
    salary_table.setStyle(_card_table_style())

    return [
        *card_header,
        summary_table,
        Spacer(1, 3 * mm),
        timeline_table,
        Spacer(1, 3 * mm),
        Paragraph("Salary", styles["section"]),
        Spacer(1, 1.5 * mm),
        salary_table,
        Spacer(1, 3 * mm),
        Paragraph("Skills Matched", styles["section"]),
        Spacer(1, 1 * mm),
        Paragraph(_paragraph_text(skills_value), styles["body"]),
        Spacer(1, 3 * mm),
        Paragraph("Job Description", styles["section"]),
        Spacer(1, 1 * mm),
        Paragraph(_paragraph_text(description_value), styles["body"]),
        Spacer(1, 3 * mm),
        Paragraph("Apply Link", styles["section"]),
        Spacer(1, 1 * mm),
        _link_cell(_shorten_for_display(apply_link, DETAILED_URL_LIMIT), styles["body"], href_value=apply_link),
    ]


def _field_cell(
    label: str,
    row: dict[str, Any],
    column: str,
    styles: dict[str, ParagraphStyle],
) -> Paragraph:
    value = _display_value(row, column)
    return Paragraph(
        f"<b>{escape(label)}:</b><br/>{_paragraph_text(value)}",
        styles["field"],
    )


def _card_table_style() -> TableStyle:
    return TableStyle(
        [
            ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#F7F5EF")),
            ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#C7C0B1")),
            ("INNERGRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#DDD7C8")),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 7),
            ("RIGHTPADDING", (0, 0), (-1, -1), 7),
            ("TOPPADDING", (0, 0), (-1, -1), 6),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ]
    )


def _table_header(styles: dict[str, ParagraphStyle]) -> list[Paragraph]:
    return [Paragraph(escape(header_label), styles["header"]) for _, header_label, _ in PDF_COLUMNS]


def _table_row(row: pd.Series, styles: dict[str, ParagraphStyle]) -> list[Paragraph]:
    cells: list[Paragraph] = []
    for source_column, _, _ in PDF_COLUMNS:
        value = row[source_column] if source_column in row.index else ""
        if source_column == "Apply Link":
            cells.append(_link_cell(value, styles["cell"]))
            continue
        style = styles["cell-right"] if source_column == "Relevance Score" else styles["cell"]
        cells.append(Paragraph(_paragraph_text(value), style))
    return cells


def _link_cell(value: Any, style: ParagraphStyle, *, href_value: str | None = None) -> Paragraph:
    raw_value = str(href_value or value or "").strip()
    if not raw_value or raw_value == DEFAULT_PDF_PLACEHOLDER:
        return Paragraph(DEFAULT_PDF_PLACEHOLDER, style)
    display_candidate = str(value or "").strip() or raw_value
    display_text = display_candidate if len(display_candidate) <= 72 else f"{display_candidate[:69]}..."
    return Paragraph(
        f'<link href="{escape(raw_value, quote=True)}">{escape(display_text)}</link>',
        style,
    )


def _paragraph_text(value: Any) -> str:
    raw_value = str(value or "").strip()
    if not raw_value:
        return DEFAULT_PDF_PLACEHOLDER
    return escape(raw_value).replace("\n", "<br/>")


def _display_value(row: dict[str, Any], column: str, *, limit: int | None = None) -> str:
    raw_value = str(row.get(column, "") or "").strip()
    if not raw_value:
        return DEFAULT_PDF_PLACEHOLDER
    if limit is not None and len(raw_value) > limit:
        truncated = raw_value[: max(limit - 3, 1)].rstrip()
        return f"{truncated}..."
    return raw_value


def _shorten_for_display(value: str, limit: int) -> str:
    if value == DEFAULT_PDF_PLACEHOLDER:
        return value
    if len(value) <= limit:
        return value
    return f"{value[: max(limit - 3, 1)].rstrip()}..."


def _format_pdf_timestamp(value: str | None) -> str:
    if value:
        try:
            parsed = datetime.fromisoformat(value.replace("Z", "+00:00")).astimezone(UTC)
            return parsed.strftime("%Y-%m-%d %H:%M UTC")
        except ValueError:
            pass
    return datetime.now(UTC).strftime("%Y-%m-%d %H:%M UTC")


def _draw_page_footer(canvas: Any, document: SimpleDocTemplate) -> None:
    canvas.saveState()
    canvas.setFont("Helvetica", 8)
    canvas.setFillColor(colors.HexColor("#666666"))
    canvas.drawRightString(document.pagesize[0] - 16 * mm, 8 * mm, f"Page {canvas.getPageNumber()}")
    canvas.restoreState()


def _draw_detailed_page_chrome(canvas: Any, document: SimpleDocTemplate) -> None:
    canvas.saveState()
    canvas.setFont("Helvetica-Bold", 8)
    canvas.setFillColor(colors.HexColor("#4D4D4D"))
    canvas.drawString(16 * mm, document.pagesize[1] - 10 * mm, "Life\u00b2? Detailed Job Listings")
    canvas.setFont("Helvetica", 8)
    canvas.setFillColor(colors.HexColor("#666666"))
    canvas.drawRightString(document.pagesize[0] - 16 * mm, 8 * mm, f"Page {canvas.getPageNumber()}")
    canvas.restoreState()
