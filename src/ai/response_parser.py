"""Parse raw LLM JSON output into validated Pydantic TOC models."""

from __future__ import annotations

import json
import re
from typing import Any

from pydantic import BaseModel, Field


class TopicItem(BaseModel):
    """Single topic and optional subtopics inside a training module."""

    title: str
    subtopics: list[str] = Field(default_factory=list)


class ModulePlan(BaseModel):
    """Single instructional module within a training day."""

    module_code: str = ""
    title: str
    duration_minutes: int = Field(default=60, gt=0)
    delivery_format: str = "Lecture"
    summary: str = ""
    topics: list[TopicItem] = Field(default_factory=list)


class DayPlan(BaseModel):
    """Day-level training plan containing ordered modules."""

    day_number: int = Field(default=1, ge=1)
    day_title: str
    date: str = ""
    modules: list[ModulePlan] = Field(default_factory=list)


class CourseMetadata(BaseModel):
    """High-level training metadata shown at the top of the TOC."""

    duration: str = ""
    date: str = ""
    target_audience: str = ""
    standard: str = ""
    level: str = ""
    delivery_mode: str = ""
    prerequisites: str = ""


class CourseTOC(BaseModel):
    """Top-level structured Training Table of Contents document."""

    course_title: str
    subtitle: str = ""
    metadata: CourseMetadata = Field(default_factory=CourseMetadata)
    executive_summary: str = ""
    learning_objectives: list[str] = Field(default_factory=list)
    days: list[DayPlan] = Field(default_factory=list)
    assessment_and_certification: str = ""
    trainer_notes: list[str] = Field(default_factory=list)


FENCE_PATTERN = re.compile(r"```(?:json)?\s*([\s\S]*?)```", re.IGNORECASE)


def extract_json_object(raw_response: str) -> dict[str, Any]:
    """Extract and decode a JSON object from an LLM response string."""
    text = raw_response.strip()
    if not text:
        raise ValueError("LLM returned an empty response.")

    fence_match = FENCE_PATTERN.search(text)
    if fence_match:
        text = fence_match.group(1).strip()

    try:
        parsed = json.loads(text)
        if isinstance(parsed, dict):
            return parsed
    except json.JSONDecodeError:
        pass

    # Fallback: locate the outermost JSON object inside prose
    start = text.find("{")
    end = text.rfind("}")
    if start != -1 and end > start:
        candidate = text[start : end + 1]
        try:
            parsed = json.loads(candidate)
            if isinstance(parsed, dict):
                return parsed
        except json.JSONDecodeError as exc:
            raise ValueError(f"Failed to parse JSON from LLM response: {exc}") from exc

    raise ValueError("LLM response did not contain a valid JSON object.")


def parse_toc_response(raw_response: str) -> CourseTOC:
    """Decode raw LLM JSON text into a `CourseTOC` instance."""
    payload = extract_json_object(raw_response)
    return CourseTOC.model_validate(payload)
