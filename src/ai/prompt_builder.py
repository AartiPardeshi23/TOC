"""Build system and user prompts from template files and parsed requirements."""

from __future__ import annotations

from pathlib import Path

from src.processing.requirement_parser import TrainingRequirements


def load_prompt_template(path: Path) -> str:
    """Read a prompt template file from disk."""
    if not path.exists():
        raise FileNotFoundError(f"Prompt template not found: {path}")
    return path.read_text(encoding="utf-8")


def build_prompts(
    requirements: TrainingRequirements,
    prompts_dir: Path,
    custom_instructions: str = "",
) -> tuple[str, str]:
    """Return `(system_prompt, user_prompt)` populated with trainer requirements."""
    system_prompt = load_prompt_template(prompts_dir / "system_prompt.txt").strip()
    user_template = load_prompt_template(prompts_dir / "toc_generation_prompt.txt")

    user_prompt = user_template.format(
        title=requirements.title,
        duration=requirements.duration,
        date=requirements.date,
        for_whom=requirements.for_whom,
        standard=requirements.standard,
        level=requirements.level,
        delivery_mode=requirements.delivery_mode,
        prerequisites=requirements.prerequisites,
        additional_details=requirements.additional_details_text(),
        custom_instructions=custom_instructions.strip() or "None",
        raw_text=requirements.raw_text,
    ).strip()

    return system_prompt, user_prompt
