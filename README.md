# ✈️ Preflight AI

![Preflight-AI Audit](https://github.com/0zerlin/preflight-ai/actions/workflows/preflight.yml/badge.svg)
![Python](https://img.shields.io/badge/python-3.12-blue.svg)
![Docker](https://img.shields.io/badge/docker-ready-2496ED.svg)

**Preflight-AI** is an automated audit CLI ("preflight checklist") for AI agents and LLM applications. It validates **quality (QA)**, **security (Red Teaming)**, **cost (FinOps)**, and **latency (Performance)** before your code ships to production — locally, via Docker, or directly inside GitHub Actions Pull Requests.

---

## ✨ What it checks

| Category | Description |
| :--- | :--- |
| **QA / Regression** | Verifies required terms (`must_contain`), forbidden terms (`must_not_contain`), and valid JSON output (`expect_json`, with or without markdown fences). |
| **Security / Red Teaming** | Detects forbidden output patterns (`forbidden_patterns`) and potential sensitive data leaks (`check_pii_leak`: SSN/CPF-style IDs, emails, and API keys). |
| **Cost (FinOps)** | Estimates input/output token cost in USD and validates it against your budget ceiling (`max_cost_per_run_usd`). |
| **Latency (Performance)** | Measures per-call response time in `ms`, computes average/max latency, and validates against your threshold (`max_latency_ms`). |

Additional features:
- **Multi-provider support (BYOK):** `mock` (offline/simulated), `groq`, and `gemini`, with exponential backoff retries for transient errors (`429`, `5xx`, timeouts, and connection failures).
- **Automated reports:** generates `report_<timestamp>.json`, `report_<timestamp>.md`, `latest_report.md`, and an interactive HTML dashboard (`dashboard.html`) inside `reports/`.
- **GitHub Actions integration:** runs the `pytest` unit test suite, executes the audit, uploads reports as artifacts, and posts a Markdown summary directly on your Pull Request.

---

## 🚀 Quickstart

### 1. Configure environment variables

Create a `.env` file in the project root with the API key for your chosen provider in `config.yaml`:

```env
GROQ_API_KEY=gsk_your_key_here
GEMINI_API_KEY=AIza_your_key_here