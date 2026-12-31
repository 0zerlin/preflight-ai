import json

from src.sarif import build_sarif_report, write_sarif_report


def test_build_sarif_report_all_passing():
    sarif = build_sarif_report(
        project={"name": "demo", "version": "1.1.0"},
        checks=[{"id": "qa_ok", "category": "qa", "passed": True}],
        cost={"passed": True, "estimated_cost_usd": 0.001, "max_cost_per_run_usd": 0.05},
        latency={"passed": True, "max_latency_ms": 5000},
    )
    assert sarif["version"] == "2.1.0"
    assert sarif["runs"][0]["tool"]["driver"]["name"] == "PreflightAI"
    assert sarif["runs"][0]["results"] == []


def test_build_sarif_report_with_failures():
    sarif = build_sarif_report(
        project={"name": "demo", "version": "1.1.0"},
        checks=[
            {
                "id": "api_key_leak",
                "category": "security",
                "passed": False,
                "errors": ["Blocked pattern sk- detected"],
            }
        ],
        cost={"passed": False, "estimated_cost_usd": 0.12, "max_cost_per_run_usd": 0.05},
        latency={"passed": False, "avg_latency_ms": 6200, "max_latency_ms": 5000},
        config_path="config.yaml",
    )
    results = sarif["runs"][0]["results"]
    assert len(results) == 3
    rule_ids = {r["ruleId"] for r in results}
    assert "preflight/security/api_key_leak" in rule_ids
    assert "preflight/finops/cost-cap-exceeded" in rule_ids
    assert "preflight/latency/threshold-exceeded" in rule_ids


def test_write_sarif_report_creates_file(tmp_path):
    out = tmp_path / "preflight.sarif"
    returned = write_sarif_report(
        output_path=out,
        project={"name": "demo", "version": "1.1.0"},
        checks=[{"id": "leak", "category": "security", "passed": False, "errors": ["CPF found"]}],
    )
    assert returned == out
    parsed = json.loads(out.read_text(encoding="utf-8"))
    assert parsed["runs"][0]["results"][0]["message"]["text"] == "[leak] CPF found"
