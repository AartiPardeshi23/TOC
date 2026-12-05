"""CLI entrypoint orchestrating requirement parsing, AI TOC generation, and HTML/PDF export."""

from __future__ import annotations

import argparse
import os
import re
import sys
from pathlib import Path

from src.ai.llm_client import LLMClient, generate_mock_toc_json
from src.ai.prompt_builder import build_prompts
from src.ai.response_parser import CourseTOC, parse_toc_response
from src.config import AppConfig
from src.generators.html_generator import generate_html_file
from src.generators.pdf_generator import generate_pdf_file
from src.processing.requirement_parser import parse_requirements_file
from src.processing.schedule_generator import CourseSchedule, build_course_schedule
from src.processing.toc_validator import validate_and_normalize_toc


def _slugify(value: str) -> str:
    slug = re.sub(r"[^a-zA-Z0-9]+", "-", value.strip().lower()).strip("-")
    return slug or "training-toc"


def _write_github_step_summary(
    toc: CourseTOC,
    schedule: CourseSchedule,
    html_path: Path,
    pdf_path: Path,
    pdf_engine: str,
    mock_mode: bool,
) -> None:
    summary_file = os.getenv("GITHUB_STEP_SUMMARY", "").strip()
    if not summary_file:
        return

    lines = [
        f"## Generated Training TOC: {toc.course_title}",
        "",
        f"- **Duration:** {toc.metadata.duration}",
        f"- **Date(s):** {toc.metadata.date}",
        f"- **For Whom:** {toc.metadata.target_audience}",
        f"- **Standard:** {toc.metadata.standard}",
        f"- **Total Days / Modules:** {schedule.total_days} day(s), {schedule.total_modules} module(s) ({schedule.total_instruction_formatted})",
        f"- **HTML Output:** `{html_path.name}`",
        f"- **PDF Output:** `{pdf_path.name}` (engine: `{pdf_engine}`)",
        f"- **Mode:** {'Mock dry-run' if mock_mode else 'Live AI gateway'}",
        "",
        "### Day Breakdown",
    ]
    for day_sched in schedule.days:
        day = day_sched.day
        date_part = f" ({day_sched.resolved_date})" if day_sched.resolved_date else ""
        lines.append(f"- **Day {day.day_number}{date_part}:** {day.day_title} — {len(day.modules)} modules ({day_sched.instruction_formatted})")

    with Path(summary_file).open("a", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Generate HTML and PDF Training TOC from a .txt requirement file.")
    parser.add_argument(
        "--input",
        type=Path,
        default=None,
        help="Path to the .txt requirement file (default: requirements/requirements.txt).",
    )
    parser.add_argument(
        "--output-name",
        type=str,
        default="",
        help="Base filename (without extension) for generated HTML and PDF files.",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=None,
        help="Output directory for generated files (default: output/).",
    )
    parser.add_argument(
        "--instructions",
        type=str,
        default="",
        help="Optional extra instructions appended to the AI prompt.",
    )
    parser.add_argument(
        "--mock",
        action="store_true",
        help="Run offline using a deterministic mock TOC instead of calling the LLM gateway.",
    )
    parser.add_argument(
        "--pdf-engine",
        choices=["auto", "weasyprint", "reportlab"],
        default="auto",
        help="PDF rendering engine (default: auto).",
    )
    return parser.parse_args(argv)


def run_pipeline(argv: list[str] | None = None) -> tuple[Path, Path]:
    """Execute the full TOC generation pipeline and return `(html_path, pdf_path)`."""
    args = parse_args(argv)
    config = AppConfig.from_env()

    input_path = (args.input or config.default_requirements_file).resolve()
    output_dir = (args.output_dir or config.default_output_dir).resolve()

    requirements = parse_requirements_file(input_path)
    system_prompt, user_prompt = build_prompts(
        requirements=requirements,
        prompts_dir=config.prompts_dir,
        custom_instructions=args.instructions,
    )

    if args.mock:
        raw_response = generate_mock_toc_json(requirements)
    else:
        client = LLMClient(config)
        raw_response = client.generate_toc(system_prompt, user_prompt)

    parsed_toc = parse_toc_response(raw_response)
    validated_toc = validate_and_normalize_toc(parsed_toc, requirements)
    schedule = build_course_schedule(validated_toc)

    base_name = _slugify(args.output_name) if args.output_name.strip() else _slugify(validated_toc.course_title)
    html_path = output_dir / f"{base_name}.html"
    pdf_path = output_dir / f"{base_name}.pdf"

    _, html_content = generate_html_file(
        toc=validated_toc,
        schedule=schedule,
        templates_dir=config.templates_dir,
        output_path=html_path,
    )
    _, engine_used = generate_pdf_file(
        html_content=html_content,
        toc=validated_toc,
        schedule=schedule,
        templates_dir=config.templates_dir,
        output_path=pdf_path,
        engine=args.pdf_engine,
    )

    _write_github_step_summary(
        toc=validated_toc,
        schedule=schedule,
        html_path=html_path,
        pdf_path=pdf_path,
        pdf_engine=engine_used,
        mock_mode=args.mock,
    )

    print(f"Course Title : {validated_toc.course_title}")
    print(f"Days/Modules : {schedule.total_days} day(s), {schedule.total_modules} module(s)")
    print(f"HTML Output  : {html_path}")
    print(f"PDF Output   : {pdf_path} (engine: {engine_used})")
    return html_path, pdf_path


def main() -> int:
    try:
        run_pipeline()
        return 0
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
