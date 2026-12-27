from src.checks.cost import run_cost_check


def test_cost_passes_within_budget():
    pricing = {"input_per_1m_usd": 1.0, "output_per_1m_usd": 2.0}

    out = run_cost_check(
        total_input_tokens=100_000,
        total_output_tokens=50_000,
        pricing=pricing,
        max_cost_usd=0.25,
    )

    assert out["category"] == "COST"
    assert out["passed"] is True
    assert out["estimated_cost_usd"] == 0.2
    assert out["errors"] == []


def test_cost_fails_when_exceeds_budget():
    pricing = {"input_per_1m_usd": 1.0, "output_per_1m_usd": 2.0}

    out = run_cost_check(
        total_input_tokens=500_000,
        total_output_tokens=500_000,
        pricing=pricing,
        max_cost_usd=1.0,
    )

    assert out["passed"] is False
    assert out["estimated_cost_usd"] == 1.5
    assert len(out["errors"]) == 1
    assert "ultrapassou o teto permitido" in out["errors"][0]


def test_cost_handles_missing_pricing_keys():
    out = run_cost_check(
        total_input_tokens=1000,
        total_output_tokens=1000,
        pricing={},
        max_cost_usd=0.0,
    )

    assert out["passed"] is True
    assert out["estimated_cost_usd"] == 0.0
