import json
from pathlib import Path
from typing import Any


def build_sarif_report(
    project: dict[str, Any],
    checks: list[dict[str, Any]],
    cost: dict[str, Any] | None = None,
    latency: dict[str, Any] | None = None,
    config_path: str = "config.yaml",
) -> dict[str, Any]:
    rules: dict[str, dict[str, Any]] = {}
    results: list[dict[str, Any]] = []

    def _add_finding(rule_id: str, name: str, short_desc: str, message: str, level: str = "error") -> None:
        if rule_id not in rules:
            rules[rule_id] = {
                "id": rule_id,
                "name": name,
                "shortDescription": {"text": short_desc},
                "defaultConfiguration": {"level": level},
            }
        results.append(
            {
                "ruleId": rule_id,
                "level": level,
                "message": {"text": message},
                "locations": [
                    {
                        "physicalLocation": {
                            "artifactLocation": {"uri": config_path},
                            "region": {"startLine": 1},
                        }
                    }
                ],
            }
        )

    for check in checks:
        if check.get("passed", True):
            continue
        check_id = str(check.get("id", "unknown"))
        category = str(check.get("category") or check.get("type") or "check").lower()
        rule_id = f"preflight/{category}/{check_id}"
        details = check.get("errors") or check.get("error") or check.get("reason") or "Check failed"
        if isinstance(details, list):
            msg = "; ".join(str(x) for x in details)
        else:
            msg = str(details)
        _add_finding(
            rule_id=rule_id,
            name=f"PreflightAI:{check_id}",
            short_desc=f"PreflightAI {category.upper()} check '{check_id}' failed",
            message=f"[{check_id}] {msg}",
            level="error",
        )

    if cost and not cost.get("passed", True):
        est = cost.get("estimated_cost_usd", "N/A")
        cap = cost.get("max_cost_per_run_usd", "N/A")
        _add_finding(
            rule_id="preflight/finops/cost-cap-exceeded",
            name="PreflightAI:CostCapExceeded",
            short_desc="Estimated LLM run cost exceeded FinOps budget cap",
            message=f"Estimated cost (${est}) exceeded cap (${cap}).",
            level="error",
        )

    if latency and not latency.get("passed", True):
        avg = latency.get("avg_latency_ms", latency.get("max_observed_ms", "N/A"))
        cap = latency.get("max_latency_ms", "N/A")
        _add_finding(
            rule_id="preflight/latency/threshold-exceeded",
            name="PreflightAI:LatencyExceeded",
            short_desc="LLM response latency exceeded configured ceiling",
            message=f"Latency ({avg}ms) exceeded maximum ({cap}ms).",
            level="error",
        )

    return {
        "$schema": "https://json.schemastore.org/sarif-2.1.0.json",
        "version": "2.1.0",
        "runs": [
            {
                "tool": {
                    "driver": {
                        "name": "PreflightAI",
                        "version": str(project.get("version", "1.1.0")),
                        "informationUri": "https://github.com/0zerlin/preflight-ai",
                        "rules": list(rules.values()),
                    }
                },
                "results": results,
            }
        ],
    }


def write_sarif_report(
    output_path: str | Path,
    project: dict[str, Any],
    checks: list[dict[str, Any]],
    cost: dict[str, Any] | None = None,
    latency: dict[str, Any] | None = None,
    config_path: str = "config.yaml",
) -> Path:
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    sarif = build_sarif_report(
        project=project,
        checks=checks,
        cost=cost,
        latency=latency,
        config_path=config_path,
    )
    path.write_text(json.dumps(sarif, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return path
