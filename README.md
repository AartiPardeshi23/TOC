# AI Training TOC Generator

Automatically generate a formatted **Training Table of Contents (TOC)** in **both HTML and PDF** formats from a plain `.txt` requirement file using a free OpenAI-compatible LLM API gateway and GitHub Actions (`workflow_dispatch`).

---

## How It Works for Trainers

1. Edit [`requirements/requirements.txt`](requirements/requirements.txt) (or add a new `.txt` file inside `requirements/`) with your training details:
   ```txt
   Title: ISO/IEC 27001:2022 Lead Implementer Workshop
   Duration: 3 Days (6 hours/day)
   Date: 2026-12-15 to 2026-12-17
   For Whom: IT Security Managers, Compliance Leads
   Standard: ISO/IEC 27001:2022
   Level: Intermediate
   Delivery Mode: Instructor-Led Live Workshop
   Prerequisites: Basic IT governance familiarity
   Other Details:
   - Focus on Clauses 4-10 and Annex A controls
   - Include a Day 3 tabletop exercise
   ```
2. Open the **Actions** tab in your GitHub repository.
3. Select **Generate Training TOC (HTML & PDF)** and click **Run workflow**.
4. Download the generated `.html` and `.pdf` files from the run's **Artifacts** section (or enable `commit_outputs` to push them to `output/`).

---

## GitHub Setup (Free AI LLM API Gateway)

In your GitHub repository go to **Settings → Secrets and variables → Actions**:

### 1. Secret
- `LLM_API_KEY`: Your API key for your free LLM gateway.

### 2. Variables (optional — defaults shown)
| Variable | Example / Default |
|---|---|
| `LLM_BASE_URL` | `https://openrouter.ai/api/v1` (OpenRouter), `https://api.groq.com/openai/v1` (Groq), `https://generativelanguage.googleapis.com/v1beta/openai` (Gemini), or `https://models.inference.ai.azure.com` (GitHub Models) |
| `LLM_MODEL` | `meta-llama/llama-3.3-70b-instruct:free` (OpenRouter), `llama-3.3-70b-versatile` (Groq), `gemini-2.5-flash` (Gemini), or `gpt-4o-mini` |

> **Tip:** You can also test the GitHub workflow without an API key by checking **dry_run_mock = true** in the `workflow_dispatch` form.

---

## Local Usage

```bash
pip install -r requirements-python.txt

# Dry-run without calling any API
python -m src.main --mock --output-name sample-toc

# Live run using environment variables
export LLM_API_KEY="your-key"
export LLM_BASE_URL="https://openrouter.ai/api/v1"
export LLM_MODEL="meta-llama/llama-3.3-70b-instruct:free"
python -m src.main --input requirements/requirements.txt
```

Run tests:
```bash
pytest
```
