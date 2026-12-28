from src.reporter import _escape_table_cell, generate_markdown_report


def test_escape_table_cell_escapes_pipes_and_normalizes_whitespace():
    raw = "line one | col\n  line two\t| end\r\n"
    assert _escape_table_cell(raw) == r"line one \| col line two \| end"


def test_generate_markdown_report_pass_without_latency():
    project = {"name": "Preflight Demo", "version": "1.0.0"}
    checks = [
        {
            "id": "qa-01",
            "category": "QA",
            "passed": True,
            "latency_ms": 120,
            "errors": [],
        }
    ]
    cost = {
        "passed": True,
        "input_tokens": 100,
        "output_tokens": 50,
        "estimated_cost_usd": 0.001234,
        "max_cost_usd": 0.05,
        "errors": [],
    }

    report = generate_markdown_report(project, "PASS", checks, cost)

    assert "## ✅ Preflight-AI Report — `PASS`" in report
    assert "**Project:** Preflight Demo (`1.0.0`)" in report
    assert "| `QA` | `qa-01` | ✅ PASS | `120ms` | OK |" in report
    assert "### Cost (FinOps)" in report
    assert "| Estimated cost | `$0.001234` |" in report
    assert "| Allowed limit | `$0.050000` |" in report
    assert "### Latency (Performance)" not in report
    assert report.endswith("\n")


def test_generate_markdown_report_fail_escapes_table_and_includes_latency_and_warnings():
    project = {"name": "Preflight Demo", "version": "1.1.0"}
    checks = [
        {
            "id": "qa-02",
            "category": "QA",
            "passed": False,
            "latency_ms": 6200,
            "errors": [
                "Missing required word: 'ok'",
                "Response snippet: col1 | col2\nline2",
            ],
        }
    ]
    cost = {
        "passed": False,
        "input_tokens": 500,
        "output_tokens": 300,
        "estimated_cost_usd": 0.08,
        "max_cost_usd": 0.05,
        "errors": ["Cost exceeded limit."],
    }
    latency = {
        "passed": False,
        "avg_latency_ms": 6200,
        "max_observed_ms": 6200,
        "max_latency_ms": 5000,
        "errors": ["Latency exceeded limit."],
    }

    report = generate_markdown_report(project, "FAIL", checks, cost, latency)

    assert "## ❌ Preflight-AI Report — `FAIL`" in report
    assert (
        r"| `QA` | `qa-02` | ❌ FAIL | `6200ms` | Missing required word: 'ok'; Response snippet: col1 \| col2 line2 |"
        in report
    )
    assert "> ⚠️ Cost exceeded limit." in report
    assert "### Latency (Performance)" in report
    assert "| Average | `6200ms` |" in report
    assert "| Max observed | `6200ms` |" in report
    assert "| Allowed limit | `5000ms` |" in report
    assert "> ⚠️ Latency exceeded limit." in report