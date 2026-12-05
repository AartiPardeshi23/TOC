"""Central configuration loaded from environment variables and defaults."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def _strip_quotes(raw_value: str) -> str:
    cleaned = raw_value.strip()
    if len(cleaned) >= 2 and cleaned[0] == cleaned[-1] and cleaned[0] in ('"', "'"):
        cleaned = cleaned[1:-1].strip()
    return cleaned


def _normalize_api_key(raw_value: str) -> str:
    """Strip whitespace, surrounding quotes, and any redundant Bearer prefix."""
    cleaned = _strip_quotes(raw_value)
    if cleaned.lower() == "bearer":
        return ""
    if cleaned.lower().startswith("bearer "):
        cleaned = _strip_quotes(cleaned[7:])
    return cleaned


def _resolve_api_key() -> str:
    """Return the first configured LLM API key from supported env vars."""
    for env_name in ("LLM_API_KEY", "OPENROUTER_API_KEY", "GROQ_API_KEY", "OPENAI_API_KEY"):
        val = _normalize_api_key(os.getenv(env_name, ""))
        if val:
            return val
    return ""


@dataclass(frozen=True)
class AppConfig:
    """Application settings for LLM gateway calls and local file paths."""

    project_root: Path
    prompts_dir: Path
    templates_dir: Path
    default_requirements_file: Path
    default_output_dir: Path
    llm_api_key: str
    llm_base_url: str
    llm_model: str
    llm_timeout_seconds: float
    llm_max_retries: int
    llm_temperature: float
    llm_max_tokens: int
    openrouter_site_url: str
    openrouter_app_name: str

    @classmethod
    def from_env(cls) -> "AppConfig":
        """Build configuration from `.env` and process environment variables."""
        load_dotenv(PROJECT_ROOT / ".env")

        return cls(
            project_root=PROJECT_ROOT,
            prompts_dir=PROJECT_ROOT / "prompts",
            templates_dir=PROJECT_ROOT / "templates",
            default_requirements_file=PROJECT_ROOT / "requirements" / "requirements.txt",
            default_output_dir=PROJECT_ROOT / "output",
            llm_api_key=_resolve_api_key(),
            llm_base_url=(_strip_quotes(os.getenv("LLM_BASE_URL", "")) or "https://openrouter.ai/api/v1").rstrip("/"),
            llm_model=_strip_quotes(os.getenv("LLM_MODEL", "")) or "meta-llama/llama-3.3-70b-instruct:free",
            llm_timeout_seconds=float(os.getenv("LLM_TIMEOUT_SECONDS", "90")),
            llm_max_retries=int(os.getenv("LLM_MAX_RETRIES", "4")),
            llm_temperature=float(os.getenv("LLM_TEMPERATURE", "0.3")),
            llm_max_tokens=int(os.getenv("LLM_MAX_TOKENS", "4096")),
            openrouter_site_url=os.getenv("OPENROUTER_SITE_URL", "").strip(),
            openrouter_app_name=os.getenv("OPENROUTER_APP_NAME", "AI-Training-TOC-Generator").strip(),
        )
