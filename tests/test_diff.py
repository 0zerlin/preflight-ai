from src.diff import compute_diff, format_diff_markdown


def test_compute_diff_cost_latency_and_status_changes():
    baseline = {
        "verdict": "PASS",
        "cost": {"estimated_cost_usd": 0.0010},
        "latency": {"avg_latency_ms": 500.0},
        "checks": [
            {"id": "qa_1", "passed": True},
            {"id": "sec_1", "passed": False},
        ],
    }
    current = {
        "verdict": "FAIL",
        "cost": {"estimated_cost_usd": 0.0012},
        "latency": {"avg_latency_ms": 400.0},
        "checks": [
            {"id": "qa_1", "passed": False},
            {"id": "sec_1", "passed": True},
        ],
    }

    diff = compute_diff(current, baseline)

    assert round(diff["cost"]["delta_usd"], 6) == 0.0002
    assert round(diff["cost"]["delta_pct"], 1) == 20.0
    assert round(diff["latency"]["delta_ms"], 1) == -100.0
    assert round(diff["latency"]["delta_pct"], 1) == -20.0
    assert diff["regressed_checks"] == ["qa_1"]
    assert diff["fixed_checks"] == ["sec_1"]


def test_format_diff_markdown_contains_table_and_sections():
    baseline = {
        "verdict": "PASS",
        "cost": {"estimated_cost_usd": 0.0005},
        "latency": {"avg_latency_ms": 200.0},
        "checks": [{"id": "qa_1", "passed": True}],
    }
    current = {
        "verdict": "PASS",
        "cost": {"estimated_cost_usd": 0.0005},
        "latency": {"avg_latency_ms": 200.0},
        "checks": [{"id": "qa_1", "passed": True}],
    }

    md = format_diff_markdown(compute_diff(current, baseline), baseline_name="base.json")

    assert "### Regression Diff (vs `base.json`)" in md
    assert "| **Cost (USD)** |" in md
    assert "| **Avg Latency** |" in md
    assert "No status changes compared to baseline." in md