from src.checks.latency import run_latency_check


def test_latency_passes_within_limit():
    results = [
        {"id": "qa-01", "latency_ms": 120},
        {"id": "sec-01", "latency_ms": 380},
    ]

    out = run_latency_check(results, max_latency_ms=500)

    assert out["category"] == "LATENCY"
    assert out["passed"] is True
    assert out["max_observed_ms"] == 380
    assert out["avg_latency_ms"] == 250.0
    assert out["errors"] == []


def test_latency_fails_when_exceeds_limit():
    results = [
        {"id": "qa-01", "latency_ms": 400},
        {"id": "sec-01", "latency_ms": 1250},
    ]

    out = run_latency_check(results, max_latency_ms=1000)

    assert out["passed"] is False
    assert out["max_observed_ms"] == 1250
    assert len(out["errors"]) == 1
    assert "sec-01 excedeu o limite: 1250ms > 1000ms." in out["errors"]


def test_latency_handles_empty_results():
    out = run_latency_check([], max_latency_ms=500)

    assert out["passed"] is True
    assert out["max_observed_ms"] == 0
    assert out["avg_latency_ms"] == 0.0
    assert out["errors"] == []
