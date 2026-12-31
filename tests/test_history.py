from src.history import append_history_entry, load_history


def test_append_and_load_history(tmp_path):
    history_file = tmp_path / "history.jsonl"

    append_history_entry(
        history_file,
        project={"name": "demo", "version": "1.1.0"},
        verdict="PASS",
        checks=[{"id": "c1", "passed": True}, {"id": "c2", "passed": True}],
        cost={"estimated_cost_usd": 0.002},
        latency={"max_observed_ms": 150, "avg_latency_ms": 120.5},
        branch="main",
        commit_sha="abc123",
    )
    append_history_entry(
        history_file,
        project={"name": "demo", "version": "1.1.0"},
        verdict="FAIL",
        checks=[{"id": "c1", "passed": True}, {"id": "c2", "passed": False}],
        cost={"estimated_cost_usd": 0.015},
        latency={"max_observed_ms": 480, "avg_latency_ms": 310.0},
        branch="feat/prompt-v2",
        commit_sha="def456",
    )

    rows = load_history(history_file)
    assert len(rows) == 2
    assert rows[0]["branch"] == "main"
    assert rows[0]["verdict"] == "PASS"
    assert rows[0]["checks_passed"] == 2
    assert rows[1]["branch"] == "feat/prompt-v2"
    assert rows[1]["verdict"] == "FAIL"
    assert rows[1]["checks_failed"] == 1
