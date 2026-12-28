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


def test_compute_diff_handles_null_cost_and_latency():
    baseline = {
        "verdict": "PASS",
        "cost": {"estimated_cost_usd": None},
        "latency": {"avg_latency_ms": None},
        "checks": [],
    }
    current = {
        "verdict": "PASS",
        "cost": {"estimated_cost_usd": 0.0001},
        "latency": {"avg_latency_ms": 50.0},
        "checks": [],
    }

    diff = compute_diff(current, baseline)

    assert diff["cost"]["baseline_usd"] == 0.0
    assert diff["cost"]["delta_pct"] is None
    assert diff["latency"]["baseline_ms"] == 0.0
    assert diff["latency"]["delta_pct"] is None

    md = format_diff_markdown(diff, baseline_name="null_base.json")
    assert "`+$0.000100` (n/a)" in md
    assert "`+50.0ms` (n/a)" in md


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


def test_format_diff_markdown_formats_negative_and_positive_deltas():
    baseline_neg = {
        "verdict": "PASS",
        "cost": {"estimated_cost_usd": 0.000376},
        "latency": {"avg_latency_ms": 643.8},
        "checks": [
            {"id": "qa_1", "passed": True},
            {"id": "sec_1", "passed": False},
        ],
    }
    current_neg = {
        "verdict": "FAIL",
        "cost": {"estimated_cost_usd": 0.000288},
        "latency": {"avg_latency_ms": 576.8},
        "checks": [
            {"id": "qa_1", "passed": False},
            {"id": "sec_1", "passed": True},
        ],
    }

    md_neg = format_diff_markdown(
        compute_diff(current_neg, baseline_neg), baseline_name="prev.json"
    )
    assert "`-$0.000088` (-23.4%)" in md_neg
    assert "`-67.0ms` (-10.4%)" in md_neg
    assert "- **Regressed:** `qa_1`" in md_neg
    assert "- **Fixed:** `sec_1`" in md_neg
    assert "No status changes compared to baseline." not in md_neg

    baseline_pos = {
        "verdict": "PASS",
        "cost": {"estimated_cost_usd": 0.0010},
        "latency": {"avg_latency_ms": 500.0},
        "checks": [{"id": "qa_1", "passed": True}],
    }
    current_pos = {
        "verdict": "PASS",
        "cost": {"estimated_cost_usd": 0.0012},
        "latency": {"avg_latency_ms": 512.5},
        "checks": [{"id": "qa_1", "passed": True}],
    }

    md_pos = format_diff_markdown(
        compute_diff(current_pos, baseline_pos), baseline_name="prev.json"
    )
    assert "`+$0.000200` (+20.0%)" in md_pos
    assert "`+12.5ms` (+2.5%)" in md_pos


def test_format_diff_markdown_avoids_negative_zero():
    baseline = {
        "verdict": "PASS",
        "cost": {"estimated_cost_usd": 1.0},
        "latency": {"avg_latency_ms": 100.0},
        "checks": [{"id": "qa_1", "passed": True}],
    }
    current = {
        "verdict": "PASS",
        "cost": {"estimated_cost_usd": 0.9999999},
        "latency": {"avg_latency_ms": 99.99},
        "checks": [{"id": "qa_1", "passed": True}],
    }

    md = format_diff_markdown(compute_diff(current, baseline), baseline_name="tiny.json")

    assert "`$0.000000` (0.0%)" in md
    assert "`0.0ms` (0.0%)" in md