"""Unit and end-to-end tests for the AI Training TOC Generator."""

from __future__ import annotations

from pathlib import Path

import httpx
import pytest

from src.ai.llm_client import LLMClient, LLMClientError
from src.ai.response_parser import parse_toc_response
from src.config import AppConfig, _normalize_api_key
from src.main import run_pipeline
from src.processing.requirement_parser import parse_requirements_text
from src.processing.schedule_generator import build_course_schedule
from src.processing.toc_validator import validate_and_normalize_toc


def test_parse_requirements_text_extracts_fields_and_notes() -> None:
    raw = """
    Title: Cloud Security Fundamentals
    Duration: 2 Days (6 hours/day)
    Date: 2026-12-20 to 2026-12-21
    For Whom: Cloud Engineers and DevSecOps Teams
    Standard: NIST CSF 2.0
    Other Details:
    - Include IAM lab
    - Cover container hardening
    """
    req = parse_requirements_text(raw)
    assert req.title == "Cloud Security Fundamentals"
    assert req.duration == "2 Days (6 hours/day)"
    assert req.date == "2026-12-20 to 2026-12-21"
    assert req.for_whom == "Cloud Engineers and DevSecOps Teams"
    assert req.standard == "NIST CSF 2.0"
    assert "- Include IAM lab" in req.additional_details


def test_response_parser_strips_markdown_fences_and_validates() -> None:
    fenced = """Here is the TOC:
```json
{
  "course_title": "Test Course",
  "days": [
    {
      "day_number": 1,
      "day_title": "Day One",
      "modules": [
        {
          "module_code": "",
          "title": "Intro Module",
          "duration_minutes": 120,
          "delivery_format": "Lecture",
          "topics": [
            {"title": "Topic A", "subtopics": ["Sub 1"]}
          ]
        }
      ]
    }
  ]
}
```
"""
    req = parse_requirements_text("Duration: 1 Day\nFor Whom: Engineers\nStandard: ISO 9001")
    toc = parse_toc_response(fenced)
    normalized = validate_and_normalize_toc(toc, req)

    assert normalized.metadata.target_audience == "Engineers"
    assert normalized.metadata.standard == "ISO 9001"
    assert normalized.days[0].modules[0].module_code == "M1.1"

    schedule = build_course_schedule(normalized)
    assert schedule.total_days == 1
    assert schedule.total_modules == 1
    assert schedule.total_instruction_formatted == "2h"


def test_end_to_end_mock_pipeline_generates_html_and_pdf(tmp_path: Path) -> None:
    req_file = tmp_path / "req.txt"
    req_file.write_text(
        "Title: DevSecOps Bootcamp\n"
        "Duration: 2 Days\n"
        "Date: 2026-12-10 to 2026-12-11\n"
        "For Whom: Platform Engineers\n"
        "Standard: OWASP SAMM\n",
        encoding="utf-8",
    )
    out_dir = tmp_path / "out"

    html_path, pdf_path = run_pipeline(
        [
            "--input",
            str(req_file),
            "--output-dir",
            str(out_dir),
            "--output-name",
            "devsecops-toc",
            "--mock",
        ]
    )

    assert html_path.exists()
    assert pdf_path.exists()
    html_text = html_path.read_text(encoding="utf-8")
    assert "DevSecOps Bootcamp" in html_text
    assert "OWASP SAMM" in html_text
    assert "2026-12-10" in html_text
    assert pdf_path.read_bytes().startswith(b"%PDF")


def test_normalize_api_key_strips_quotes_and_bearer_prefix() -> None:
    assert _normalize_api_key('  "sk-or-v1-abc123"  ') == "sk-or-v1-abc123"
    assert _normalize_api_key("'Bearer sk-or-v1-abc123'") == "sk-or-v1-abc123"
    assert _normalize_api_key("Bearer sk-or-v1-abc123") == "sk-or-v1-abc123"
    assert _normalize_api_key('""') == ""
    assert _normalize_api_key("Bearer   ") == ""


def test_llm_client_401_includes_actionable_guidance(monkeypatch: pytest.MonkeyPatch) -> None:
    def fake_handler(request: httpx.Request) -> httpx.Response:
        assert request.headers["Authorization"] == "Bearer sk-or-v1-test"
        return httpx.Response(401, json={"error": {"message": "Missing Authentication header", "code": 401}})

    transport = httpx.MockTransport(fake_handler)
    real_client = httpx.Client

    def mock_client(*args, **kwargs) -> httpx.Client:
        kwargs["transport"] = transport
        return real_client(*args, **kwargs)

    monkeypatch.setattr(httpx, "Client", mock_client)
    monkeypatch.setenv("LLM_API_KEY", '"Bearer sk-or-v1-test"')

    config = AppConfig.from_env()
    client = LLMClient(config)
    with pytest.raises(LLMClientError, match="no quotes or 'Bearer ' prefix"):
        client.generate_toc("sys", "user")


def test_llm_client_falls_back_to_v1_when_root_returns_html(monkeypatch: pytest.MonkeyPatch) -> None:
    seen_urls: list[str] = []

    def fake_handler(request: httpx.Request) -> httpx.Response:
        seen_urls.append(str(request.url))
        if request.url.path == "/chat/completions":
            return httpx.Response(200, text="<!doctype html><html></html>", headers={"content-type": "text/html"})
        if request.url.path == "/v1/chat/completions":
            return httpx.Response(
                200,
                json={"choices": [{"message": {"content": '{"course_title":"OK","days":[]}'}}]},
            )
        return httpx.Response(404)

    transport = httpx.MockTransport(fake_handler)
    real_client = httpx.Client

    def mock_client(*args, **kwargs) -> httpx.Client:
        kwargs["transport"] = transport
        return real_client(*args, **kwargs)

    monkeypatch.setattr(httpx, "Client", mock_client)
    monkeypatch.setenv("LLM_API_KEY", "test-key")
    monkeypatch.setenv("LLM_BASE_URL", "https://apigw.nubeera.com")

    config = AppConfig.from_env()
    result = LLMClient(config).generate_toc("sys", "user")
    assert '"course_title":"OK"' in result
    assert seen_urls == [
        "https://apigw.nubeera.com/chat/completions",
        "https://apigw.nubeera.com/v1/chat/completions",
    ]


def test_llm_client_502_html_retries_and_summarizes_title(monkeypatch: pytest.MonkeyPatch) -> None:
    calls = 0

    def fake_handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        return httpx.Response(
            502,
            text="<!DOCTYPE html><html><head><title>nubeera.com | 502: Bad gateway</title></head></html>",
            headers={"content-type": "text/html"},
        )

    transport = httpx.MockTransport(fake_handler)
    real_client = httpx.Client

    def mock_client(*args, **kwargs) -> httpx.Client:
        kwargs["transport"] = transport
        return real_client(*args, **kwargs)

    monkeypatch.setattr(httpx, "Client", mock_client)
    monkeypatch.setattr("src.ai.llm_client.time.sleep", lambda _: None)
    monkeypatch.setenv("LLM_API_KEY", "test-key")
    monkeypatch.setenv("LLM_BASE_URL", "https://apigw.nubeera.com/v1")
    monkeypatch.setenv("LLM_MAX_RETRIES", "3")

    config = AppConfig.from_env()
    with pytest.raises(LLMClientError, match=r"nubeera\.com \| 502: Bad gateway.*after 3 attempt\(s\)"):
        LLMClient(config).generate_toc("sys", "user")
    assert calls == 3
