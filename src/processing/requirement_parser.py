"""Parse trainer-authored `.txt` requirement files into structured fields."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

KEY_ALIASES: dict[str, str] = {
    "title": "title",
    "course": "title",
    "course title": "title",
    "course name": "title",
    "training title": "title",
    "topic": "title",
    "subject": "title",
    "duration": "duration",
    "length": "duration",
    "total duration": "duration",
    "hours": "duration",
    "days": "duration",
    "date": "date",
    "dates": "date",
    "training date": "date",
    "training dates": "date",
    "schedule": "date",
    "for whom": "for_whom",
    "audience": "for_whom",
    "target audience": "for_whom",
    "participants": "for_whom",
    "learners": "for_whom",
    "trainees": "for_whom",
    "standard": "standard",
    "standards": "standard",
    "framework": "standard",
    "certification": "standard",
    "compliance": "standard",
    "reference standard": "standard",
    "level": "level",
    "skill level": "level",
    "difficulty": "level",
    "delivery": "delivery_mode",
    "delivery mode": "delivery_mode",
    "mode": "delivery_mode",
    "format": "delivery_mode",
    "prerequisites": "prerequisites",
    "prereqs": "prerequisites",
    "pre-requisites": "prerequisites",
}

MULTI_LINE_DETAIL_KEYS = {
    "notes",
    "note",
    "details",
    "other details",
    "other info",
    "other",
    "objectives",
    "learning objectives",
    "description",
    "agenda",
    "topics",
    "requirements",
    "special instructions",
}

KEY_VALUE_PATTERN = re.compile(r"^\s*([A-Za-z][A-Za-z0-9 /&_-]{1,40})\s*[:=]\s*(.*)$")


@dataclass
class TrainingRequirements:
    """Normalized training requirements extracted from a `.txt` file."""

    title: str = "Customized Professional Training Program"
    duration: str = "1 Day (6 hours)"
    date: str = "To Be Scheduled"
    for_whom: str = "Professionals and Practitioners"
    standard: str = "Industry Best Practices"
    level: str = "Intermediate"
    delivery_mode: str = "Instructor-Led Training"
    prerequisites: str = "None specified"
    additional_details: list[str] = field(default_factory=list)
    raw_text: str = ""
    source_path: Path | None = None

    def additional_details_text(self) -> str:
        """Render additional notes as a readable multi-line string."""
        if not self.additional_details:
            return "None specified"
        return "\n".join(self.additional_details)


def parse_requirements_text(raw_text: str, source_path: Path | None = None) -> TrainingRequirements:
    """Parse raw text from a requirement file into `TrainingRequirements`."""
    cleaned = raw_text.strip()
    if not cleaned:
        raise ValueError("Requirement file is empty. Provide training details before generating a TOC.")

    req = TrainingRequirements(raw_text=cleaned, source_path=source_path)
    active_field: str | None = None
    in_details_section = False

    for line in cleaned.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue

        match = KEY_VALUE_PATTERN.match(line)
        if match:
            raw_key = match.group(1).strip().lower()
            value = match.group(2).strip()

            canonical = KEY_ALIASES.get(raw_key)
            if canonical:
                active_field = canonical
                in_details_section = False
                if value:
                    setattr(req, canonical, value)
                continue

            if raw_key in MULTI_LINE_DETAIL_KEYS:
                active_field = None
                in_details_section = True
                if value:
                    req.additional_details.append(value)
                continue

            # Unknown key: preserve cleanly in additional details
            active_field = None
            in_details_section = True
            req.additional_details.append(f"{match.group(1).strip()}: {value}" if value else match.group(1).strip())
            continue

        # Continuation or freeform text line
        if in_details_section or active_field is None:
            req.additional_details.append(stripped)
        else:
            existing = getattr(req, active_field)
            setattr(req, active_field, f"{existing} {stripped}".strip())

    return req


def parse_requirements_file(file_path: Path) -> TrainingRequirements:
    """Load and parse a `.txt` requirement file from disk."""
    if not file_path.exists():
        raise FileNotFoundError(f"Requirement file not found: {file_path}")
    if not file_path.is_file():
        raise ValueError(f"Requirement path is not a file: {file_path}")

    content = file_path.read_text(encoding="utf-8-sig")
    return parse_requirements_text(content, source_path=file_path)
