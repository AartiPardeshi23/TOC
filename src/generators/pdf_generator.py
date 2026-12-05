"""Generate print-ready PDF output via WeasyPrint (primary) or ReportLab (fallback)."""

from __future__ import annotations

from pathlib import Path
from xml.sax.saxutils import escape

from src.ai.response_parser import CourseTOC
from src.processing.schedule_generator import CourseSchedule


def generate_pdf_file(
    html_content: str,
    toc: CourseTOC,
    schedule: CourseSchedule,
    templates_dir: Path,
    output_path: Path,
    engine: str = "auto",
) -> tuple[Path, str]:
    """Generate a PDF file at `output_path` and return `(output_path, engine_used)`."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    chosen = engine.lower().strip()

    if chosen not in {"auto", "weasyprint", "reportlab"}:
        raise ValueError(f"Unsupported PDF engine '{engine}'. Choose auto, weasyprint, or reportlab.")

    if chosen in {"auto", "weasyprint"}:
        try:
            _render_with_weasyprint(html_content, templates_dir, output_path)
            return output_path, "weasyprint"
        except (ImportError, OSError):
            if chosen == "weasyprint":
                raise

    _render_with_reportlab(toc, schedule, output_path)
    return output_path, "reportlab"


def _render_with_weasyprint(html_content: str, templates_dir: Path, output_path: Path) -> None:
    from weasyprint import HTML  # type: ignore[import-not-found]

    HTML(string=html_content, base_url=str(templates_dir)).write_pdf(str(output_path))


def _render_with_reportlab(toc: CourseTOC, schedule: CourseSchedule, output_path: Path) -> None:
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import mm
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

    doc = SimpleDocTemplate(
        str(output_path),
        pagesize=A4,
        leftMargin=16 * mm,
        rightMargin=16 * mm,
        topMargin=16 * mm,
        bottomMargin=16 * mm,
        title=toc.course_title,
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "TocTitle",
        parent=styles["Title"],
        fontSize=19,
        leading=23,
        textColor=colors.HexColor("#0f172a"),
        alignment=0,
        spaceAfter=4,
    )
    subtitle_style = ParagraphStyle(
        "TocSubtitle",
        parent=styles["Normal"],
        fontSize=10.5,
        leading=14,
        textColor=colors.HexColor("#475569"),
        spaceAfter=10,
    )
    heading_style = ParagraphStyle(
        "TocHeading",
        parent=styles["Heading2"],
        fontSize=12.5,
        leading=16,
        textColor=colors.HexColor("#1e3a8a"),
        spaceBefore=12,
        spaceAfter=6,
    )
    day_style = ParagraphStyle(
        "TocDay",
        parent=styles["Heading3"],
        fontSize=11,
        leading=15,
        textColor=colors.white,
        backColor=colors.HexColor("#1e3a8a"),
        borderPadding=(6, 8, 6, 8),
        spaceBefore=10,
        spaceAfter=6,
    )
    body_style = ParagraphStyle(
        "TocBody",
        parent=styles["Normal"],
        fontSize=9.5,
        leading=13.5,
        textColor=colors.HexColor("#1e293b"),
        spaceAfter=4,
    )
    bullet_style = ParagraphStyle(
        "TocBullet",
        parent=body_style,
        leftIndent=14,
        spaceAfter=2,
    )
    sub_bullet_style = ParagraphStyle(
        "TocSubBullet",
        parent=body_style,
        leftIndent=26,
        fontSize=9,
        textColor=colors.HexColor("#475569"),
        spaceAfter=2,
    )

    story: list = []
    story.append(Paragraph(escape(toc.course_title), title_style))
    if toc.subtitle:
        story.append(Paragraph(escape(toc.subtitle), subtitle_style))

    meta_rows = [
        ["Duration", toc.metadata.duration, "Training Date(s)", toc.metadata.date],
        ["For Whom", toc.metadata.target_audience, "Standard", toc.metadata.standard],
        ["Level / Mode", f"{toc.metadata.level} | {toc.metadata.delivery_mode}", "Prerequisites", toc.metadata.prerequisites],
    ]
    meta_table = Table(
        [[Paragraph(f"<b>{escape(str(c))}</b>" if i % 2 == 0 else escape(str(c)), body_style) for i, c in enumerate(row)] for row in meta_rows],
        colWidths=[28 * mm, 61 * mm, 28 * mm, 61 * mm],
    )
    meta_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#f8fafc")),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    story.append(meta_table)
    story.append(Spacer(1, 8))

    story.append(
        Paragraph(
            f"<b>Summary:</b> {schedule.total_days} Day(s) &bull; {schedule.total_modules} Module(s) &bull; "
            f"{escape(schedule.total_instruction_formatted)} Instructional Time",
            body_style,
        )
    )

    story.append(Paragraph("Executive Summary", heading_style))
    story.append(Paragraph(escape(toc.executive_summary), body_style))

    if toc.learning_objectives:
        story.append(Paragraph("Learning Objectives", heading_style))
        for obj in toc.learning_objectives:
            story.append(Paragraph(f"&bull; {escape(obj)}", bullet_style))

    story.append(Paragraph("Detailed Table of Contents & Schedule", heading_style))
    for day_sched in schedule.days:
        day = day_sched.day
        date_suffix = f" ({day_sched.resolved_date})" if day_sched.resolved_date else ""
        story.append(
            Paragraph(
                f"Day {day.day_number}: {escape(day.day_title)}{escape(date_suffix)} — {escape(day_sched.instruction_formatted)}",
                day_style,
            )
        )

        table_data = [["Time", "Code", "Session", "Duration", "Format"]]
        for slot in day_sched.slots:
            table_data.append(
                [
                    f"{slot.start_time} - {slot.end_time}",
                    slot.code or "-",
                    slot.title,
                    slot.duration_formatted,
                    slot.delivery_format,
                ]
            )

        sched_table = Table(
            [[Paragraph(escape(str(cell)), body_style) for cell in row] for row in table_data],
            colWidths=[34 * mm, 16 * mm, 80 * mm, 22 * mm, 26 * mm],
        )
        sched_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#eff6ff")),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("TOPPADDING", (0, 0), (-1, -1), 4),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ]
            )
        )
        story.append(sched_table)
        story.append(Spacer(1, 6))

        for module in day.modules:
            story.append(
                Paragraph(
                    f"<b>{escape(module.module_code)} — {escape(module.title)}</b> "
                    f"({escape(module.delivery_format)}, {module.duration_minutes} min)",
                    body_style,
                )
            )
            if module.summary:
                story.append(Paragraph(escape(module.summary), bullet_style))
            for topic in module.topics:
                story.append(Paragraph(f"&bull; <b>{escape(topic.title)}</b>", bullet_style))
                for sub in topic.subtopics:
                    story.append(Paragraph(f"- {escape(sub)}", sub_bullet_style))
            story.append(Spacer(1, 4))

    if toc.assessment_and_certification:
        story.append(Paragraph("Assessment & Certification", heading_style))
        story.append(Paragraph(escape(toc.assessment_and_certification), body_style))

    if toc.trainer_notes:
        story.append(Paragraph("Trainer Facilitation Notes", heading_style))
        for note in toc.trainer_notes:
            story.append(Paragraph(f"&bull; {escape(note)}", bullet_style))

    doc.build(story)
