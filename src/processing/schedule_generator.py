"""Generate daily time blocks, breaks, and summary metrics for a validated TOC."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta

from src.ai.response_parser import CourseTOC, DayPlan

ISO_DATE_PATTERN = re.compile(r"\b(\d{4}-\d{2}-\d{2})\b")


@dataclass(frozen=True)
class ScheduleSlot:
    """Single timeline entry (instructional module or break) in a training day."""

    start_time: str
    end_time: str
    code: str
    title: str
    duration_minutes: int
    duration_formatted: str
    delivery_format: str
    is_break: bool = False


@dataclass(frozen=True)
class DaySchedule:
    """Computed schedule and date info for one day."""

    day: DayPlan
    resolved_date: str
    instruction_minutes: int
    instruction_formatted: str
    slots: list[ScheduleSlot]


@dataclass(frozen=True)
class CourseSchedule:
    """Aggregated schedule and summary counts across the entire course."""

    days: list[DaySchedule]
    total_days: int
    total_modules: int
    total_instruction_minutes: int
    total_instruction_formatted: str


def format_duration(minutes: int) -> str:
    """Format minutes into a compact human-readable duration (e.g. `1h 30m`)."""
    hours, rem = divmod(max(0, minutes), 60)
    if hours and rem:
        return f"{hours}h {rem}m"
    if hours:
        return f"{hours}h"
    return f"{rem}m"


def _fmt_clock(dt: datetime) -> str:
    return dt.strftime("%I:%M %p").lstrip("0")


def _extract_start_date(date_text: str) -> date | None:
    match = ISO_DATE_PATTERN.search(date_text)
    if not match:
        return None
    try:
        return date.fromisoformat(match.group(1))
    except ValueError:
        return None


def _build_day_slots(day: DayPlan, start_hour: int = 9, start_minute: int = 0) -> tuple[list[ScheduleSlot], int]:
    cursor = datetime.combine(date.today(), time(hour=start_hour, minute=start_minute))
    slots: list[ScheduleSlot] = []
    instruction_minutes = 0
    morning_break_inserted = False
    lunch_break_inserted = False

    for idx, module in enumerate(day.modules):
        # Insert a 15m morning break after ~90-150 min if more modules follow
        if not morning_break_inserted and instruction_minutes >= 90 and idx < len(day.modules):
            break_end = cursor + timedelta(minutes=15)
            slots.append(
                ScheduleSlot(
                    start_time=_fmt_clock(cursor),
                    end_time=_fmt_clock(break_end),
                    code="",
                    title="Morning Tea / Coffee Break",
                    duration_minutes=15,
                    duration_formatted="15m",
                    delivery_format="Break",
                    is_break=True,
                )
            )
            cursor = break_end
            morning_break_inserted = True

        # Insert a 45m lunch break once cumulative instruction reaches 180+ min
        if not lunch_break_inserted and instruction_minutes >= 180 and idx < len(day.modules):
            lunch_end = cursor + timedelta(minutes=45)
            slots.append(
                ScheduleSlot(
                    start_time=_fmt_clock(cursor),
                    end_time=_fmt_clock(lunch_end),
                    code="",
                    title="Lunch Break",
                    duration_minutes=45,
                    duration_formatted="45m",
                    delivery_format="Break",
                    is_break=True,
                )
            )
            cursor = lunch_end
            lunch_break_inserted = True

        mod_end = cursor + timedelta(minutes=module.duration_minutes)
        slots.append(
            ScheduleSlot(
                start_time=_fmt_clock(cursor),
                end_time=_fmt_clock(mod_end),
                code=module.module_code,
                title=module.title,
                duration_minutes=module.duration_minutes,
                duration_formatted=format_duration(module.duration_minutes),
                delivery_format=module.delivery_format,
                is_break=False,
            )
        )
        cursor = mod_end
        instruction_minutes += module.duration_minutes

    return slots, instruction_minutes


def build_course_schedule(toc: CourseTOC) -> CourseSchedule:
    """Build daily schedules and summary metrics from a validated `CourseTOC`."""
    start_date = _extract_start_date(toc.metadata.date)
    day_schedules: list[DaySchedule] = []
    total_modules = 0
    total_minutes = 0

    for offset, day in enumerate(toc.days):
        if day.date.strip():
            resolved_date = day.date.strip()
        elif start_date is not None:
            resolved_date = (start_date + timedelta(days=offset)).isoformat()
        else:
            resolved_date = ""

        slots, day_minutes = _build_day_slots(day)
        day_schedules.append(
            DaySchedule(
                day=day,
                resolved_date=resolved_date,
                instruction_minutes=day_minutes,
                instruction_formatted=format_duration(day_minutes),
                slots=slots,
            )
        )
        total_modules += len(day.modules)
        total_minutes += day_minutes

    return CourseSchedule(
        days=day_schedules,
        total_days=len(day_schedules),
        total_modules=total_modules,
        total_instruction_minutes=total_minutes,
        total_instruction_formatted=format_duration(total_minutes),
    )
