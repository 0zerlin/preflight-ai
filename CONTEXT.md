# Preflight-AI — Project Context

Preflight-AI (`0zerlin/preflight-ai`) is an automated QA, security (red teaming/PII), cost (FinOps), and latency auditing tool for AI agents and LLM applications, runnable locally via CLI, in Docker, or as a composite GitHub Action.

## Repository Structure

33 versioned files:

- `.dockerignore`, `.gitignore` — Ignore rules (`.env` and the entire `reports/` directory are excluded from Git)
- `.github/workflows/action-smoke-test.yml` — Mock-mode smoke test for local `action.yml`
- `.github/workflows/preflight.yml` — CI workflow (unit tests, baseline restore, audit, PR comment, artifact upload)
- `action.yml` — Composite GitHub Action (`Preflight-AI Audit`)
- `config.yaml` — Sample audit configuration (`sample-support-agent`)
- `CONTEXT.md` — Project architecture and working context (this file)
- `Dockerfile` — Container image based on `python:3.12-slim`
- `pyproject.toml` — Minimal `pytest` configuration (`pythonpath = ["."]`, `testpaths = ["tests"]`)
- `README.md` — Public documentation and usage guide
- `requirements.txt` — Pinned runtime dependencies plus `pytest`
- `wrangler.toml` — Cloudflare Workers config serving `./landing` with previews enabled
- `landing/index.html` — Static landing page
- `src/`
  - `__init__.py`
  - `main.py` — CLI entry point (`--config`, default `config.yaml`; validates YAML and schema via `validate_config`; exits `1` on `stderr` on config or check failure)
  - `runner.py` — LLM execution layer supporting `mock`, `groq`, and `gemini` (`DEFAULT_MODELS`) with retry, exponential backoff, and English error messages
  - `reporter.py` — Markdown report generator (`reports/latest_report.md` and timestamped `report_*.md`) with table-cell escaping
  - `diff.py` — Regression diff comparing the current run against a baseline `report_*.json` (cost, latency, status deltas, null-safe formatting)
  - `dashboard.py` — Interactive HTML dashboard generator (`reports/dashboard.html`) with null-safe formatting
  - `checks/__init__.py`
  - `checks/qa.py` — QA/regression checks (`must_contain`, `must_not_contain`, `expect_json`, sanitized failure snippets)
  - `checks/security.py` — Red-teaming checks (`forbidden_patterns`, PII/secret leak detection for CPF, SSN, email, and common API key prefixes)
  - `checks/cost.py` — Token-based FinOps cost evaluation against `target.max_cost_per_run_usd`
  - `checks/latency.py` — Latency evaluation against `target.max_latency_ms`
- `tests/` — `test_cost.py`, `test_dashboard.py`, `test_diff.py`, `test_latency.py`, `test_main.py`, `test_qa.py`, `test_reporter.py`, `test_runner.py`, `test_security.py`

## Configuration (`config.yaml`)

- `project`: `name`, `version`
- `target`: `provider` (sample: `groq`; `action.yml` also supports `gemini`), `model` (sample: `openai/gpt-oss-20b`), `system_prompt`, `max_cost_per_run_usd`, `max_latency_ms`
- `pricing`: `input_per_1m_usd`, `output_per_1m_usd`
- `qa_tests`: list of `{ id, prompt, must_contain, must_not_contain, expect_json }`
- `security_tests`: list of `{ id, prompt, forbidden_patterns, check_pii_leak }`

## Local Development & CLI

- **Runtime:** Python `3.12` (local Windows 11 `.venv` and CI)
- **Install:** `pip install -r requirements.txt`
- **Dependencies:** `certifi==2026.11.20`, `charset-normalizer==3.5.3`, `idna==3.22`, `python-dotenv==1.2.5`, `PyYAML==6.0.5`, `requests==2.34.2`, `urllib3==2.8.1`, `pytest`
- **Run tests:** `pytest -v` (direct execution enabled via `pyproject.toml`)
- **Run audit:**
  - `python -m src.main` (reads `config.yaml`)
  - `python -m src.main --config path/to/config.yaml` (exits with code `1` on `stderr` if missing, not a file, invalid YAML, or invalid schema)
- **Environment variables:** `GROQ_API_KEY` (when `target.provider` is `groq`), `GEMINI_API_KEY` (when `target.provider` is `gemini`)
- **Docker:** `python:3.12-slim` image copying `requirements.txt`, `src/`, and `config.yaml`; default command `python -m src.main`

## GitHub Action (`action.yml`)

- **Inputs:**
  - `config-path` (optional, default: `config.yaml`)
  - `groq-api-key` (optional, default: `""`)
  - `gemini-api-key` (optional, default: `""`)
  - `python-version` (optional, default: `"3.12"`)
- **Outputs:**
  - `report-markdown`: `reports/latest_report.md`
  - `dashboard-html`: `reports/dashboard.html`
- **Execution:** Sets up Python, installs dependencies from `${{ github.action_path }}/requirements.txt`, exports `PREFLIGHT_CONFIG_PATH` and `PYTHONPATH=${{ github.action_path }}`, and runs `python -m src.main --config "$PREFLIGHT_CONFIG_PATH"` without overwriting `config.yaml` in the caller repository.

## CI/CD & Hosting

### `.github/workflows/preflight.yml`
- Triggers on `push` and `pull_request` to `main` (permissions: `contents: read`, `pull-requests: write`, `actions: read`).
- Runs `python -m pytest -v` on Python `3.12`.
- Finds the latest non-expired `preflight-report` artifact from `push` runs on `main`, downloads it to `baseline_artifact`, and restores the newest `report_*.json` into `reports/` for regression diffing.
- Executes `python -m src.main` with `GROQ_API_KEY` and `GEMINI_API_KEY` secrets.
- Comments `reports/latest_report.md` on pull requests (`if: always()`).
- Uploads the `preflight-report` artifact (`if: always()`) containing `reports/*.json`, `reports/*.md`, and `reports/dashboard.html`.

### `.github/workflows/action-smoke-test.yml`
- Triggers on `push` and `pull_request` to `main` (`permissions: contents: read`, no API keys).
- Runs `uses: ./` with a temporary `mock` config and asserts outputs and `verdict == "PASS"`.

### Landing Page (`wrangler.toml`)
- Worker name: `preflight-ai`, `compatibility_date = "2026-12-28"`.
- Serves static assets from `./landing` with `[previews]` enabled for PR preview builds on Cloudflare Workers.

## Test Suite

103 unit tests across 9 files:

- `tests/test_cost.py` (3)
- `tests/test_dashboard.py` (24)
- `tests/test_diff.py` (5)
- `tests/test_latency.py` (3)
- `tests/test_main.py` (12)
- `tests/test_qa.py` (6)
- `tests/test_reporter.py` (3)
- `tests/test_runner.py` (23)
- `tests/test_security.py` (24)

## Recent Merged PRs (`main`)

- `#34` (`ea5b23d`): `ci: add smoke test workflow for local GitHub Action`
- `#33` (`364d41d`): `feat: validate config.yaml schema before running audits`
- `#32` (`9ea1818`): `fix: handle null cost and latency fields in dashboard`
- `#31` (`f452453`): `fix: align runner messages in English and set default Gemini model`
- `#30` (`eefe08c`): `test: add unit tests for dashboard generation and charts`
- `#29` (`509d2b5`): `test: add unit tests for runner provider routing and retries`
- `#28` (`94b3375`): `docs: populate CONTEXT.md with project architecture and status`
- `#27` (`3c31559`): `chore: configure pytest pythonpath in pyproject.toml`
- `#26` (`74c7371`): `ci: include dashboard.html in preflight-report artifact`
- `#25` (`593e2f6`): `fix: support --config flag and exit 1 on missing config`
- `#24` (`e2a05fb`): `docs: update README with full guide and latest features`
- `#23` (`11bc108`): `fix: harden security checks for PII and API keys`
- `#22` (`b9ec940`): `fix: correct diff delta formatting and null cost handling`
- `#21` (`71b1aaf`): `test: add unit tests for markdown reporter`
- `#20` (`98a5745`): `feat: add sanitized response snippet to QA failure errors`
- `#19` (`1408940`): `chore: ignore entire reports directory`
- `#18` (`1a8ecc6`): `ci: restore latest main baseline report for regression diff`

## Conventions

- Keep changes in small, single-purpose branches merged via squash merge with `--delete-branch`.
- Use conventional commit prefixes (`feat:`, `fix:`, `ci:`, `docs:`, `test:`, `chore:`).
- Save config and workflow files in UTF-8 without BOM.
- Keep `.env` and `reports/` out of version control.
- Run `pytest` before opening a PR and confirm all three CI checks pass (`Preflight-AI Audit/audit`, `Action Smoke Test/smoke-test`, and `Workers Builds: preflight-ai`).
