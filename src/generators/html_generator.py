"""Render standalone HTML output from Jinja2 templates and CSS."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape

from src.ai.response_parser import CourseTOC
from src.processing.schedule_generator import CourseSchedule


def render_toc_html(
    toc: CourseTOC,
    schedule: CourseSchedule,
    templates_dir: Path,
    generated_at: str | None = None,
) -> str:
    """Render a self-contained HTML string with inlined CSS."""
    timestamp = generated_at or datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    css_path = templates_dir / "styles.css"
    raw_css = css_path.read_text(encoding="utf-8") if css_path.exists() else ""
    rendered_css = raw_css.replace("{{ generated_at }}", timestamp)

    env = Environment(
        loader=FileSystemLoader(str(templates_dir)),
        autoescape=select_autoescape(["html", "xml"]),
    )
    template = env.get_template("toc_template.html")
    return template.render(
        toc=toc,
        schedule=schedule,
        inline_css=rendered_css,
        generated_at=timestamp,
    )


def generate_html_file(
    toc: CourseTOC,
    schedule: CourseSchedule,
    templates_dir: Path,
    output_path: Path,
    generated_at: str | None = None,
) -> tuple[Path, str]:
    """Write the standalone HTML TOC to `output_path` and return `(path, html_content)`."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    html_content = render_toc_html(
        toc=toc,
        schedule=schedule,
        templates_dir=templates_dir,
        generated_at=generated_at,
    )
    output_path.write_text(html_content, encoding="utf-8")
    return output_path, html_content
