"""Validate and normalize parsed TOC data against trainer requirements."""

from __future__ import annotations

from src.ai.response_parser import CourseTOC
from src.processing.requirement_parser import TrainingRequirements


def validate_and_normalize_toc(toc: CourseTOC, requirements: TrainingRequirements) -> CourseTOC:
    """Validate structural completeness and backfill missing metadata from requirements."""
    if not toc.course_title.strip():
        toc.course_title = requirements.title

    meta = toc.metadata
    if not meta.duration.strip():
        meta.duration = requirements.duration
    if not meta.date.strip():
        meta.date = requirements.date
    if not meta.target_audience.strip():
        meta.target_audience = requirements.for_whom
    if not meta.standard.strip():
        meta.standard = requirements.standard
    if not meta.level.strip():
        meta.level = requirements.level
    if not meta.delivery_mode.strip():
        meta.delivery_mode = requirements.delivery_mode
    if not meta.prerequisites.strip():
        meta.prerequisites = requirements.prerequisites

    if not toc.days:
        raise ValueError("Generated TOC contains no training days.")

    for day_idx, day in enumerate(toc.days, start=1):
        day.day_number = day_idx
        if not day.day_title.strip():
            day.day_title = f"Training Day {day_idx}"
        if not day.modules:
            raise ValueError(f"Day {day_idx} ('{day.day_title}') contains no modules.")

        for mod_idx, module in enumerate(day.modules, start=1):
            if not module.module_code.strip():
                module.module_code = f"M{day_idx}.{mod_idx}"
            if not module.title.strip():
                raise ValueError(f"Module {module.module_code} on Day {day_idx} has an empty title.")
            if not module.delivery_format.strip():
                module.delivery_format = "Lecture"
            if not module.topics:
                raise ValueError(
                    f"Module {module.module_code} ('{module.title}') must include at least one topic."
                )

    if not toc.executive_summary.strip():
        toc.executive_summary = (
            f"Structured {meta.duration} training program designed for {meta.target_audience} "
            f"aligned with {meta.standard}."
        )

    return toc
