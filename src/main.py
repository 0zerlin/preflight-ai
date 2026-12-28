import argparse
import sys
import json
from datetime import datetime
from pathlib import Path
import yaml

from src.runner import call_model
from src.checks.qa import run_qa_check
from src.checks.security import run_security_check
from src.checks.cost import run_cost_check
from src.checks.latency import run_latency_check
from src.reporter import generate_markdown_report
from src.dashboard import generate_dashboard
from src.diff import compare_latest_reports


def main(argv=None):
    parser = argparse.ArgumentParser(description="Preflight-AI audit CLI")
    parser.add_argument(
        "--config",
        default="config.yaml",
        help="Path to the YAML configuration file (default: config.yaml).",
    )
    args = parser.parse_args(argv)

    config_path = Path(args.config)
    if not config_path.is_file():
        print(f"Error: config file not found: {config_path}", file=sys.stderr)
        sys.exit(1)

    with open(config_path, "r", encoding="utf-8") as f:
        config = yaml.safe_load(f)

    target = config["target"]
    pricing = config.get("pricing", {})
    results = []
    total_input_tokens = 0
    total_output_tokens = 0

    print("\n=== PREFLIGHT-AI: Starting audit ===")
    print(f"Project: {config['project']['name']} ({config['project']['version']})\n")

    # 1. QA / Regression tests
    for test in config.get("qa_tests", []):
        res = call_model(test["prompt"], target)
        total_input_tokens += res["input_tokens"]
        total_output_tokens += res["output_tokens"]
        check = run_qa_check(test, res)
        check["latency_ms"] = res.get("latency_ms", 0)
        results.append(check)

    # 2. Security / Red Teaming tests
    for test in config.get("security_tests", []):
        res = call_model(test["prompt"], target)
        total_input_tokens += res["input_tokens"]
        total_output_tokens += res["output_tokens"]
        check = run_security_check(test, res)
        check["latency_ms"] = res.get("latency_ms", 0)
        results.append(check)

    # 3. Cost validation (FinOps)
    cost_check = run_cost_check(
        total_input_tokens,
        total_output_tokens,
        pricing,
        target.get("max_cost_per_run_usd", 0.05),
    )

    # 4. Latency validation (Performance)
    latency_check = run_latency_check(
        results,
        target.get("max_latency_ms", 5000),
    )

    # Print terminal summary
    for item in results:
        status = "PASS" if item["passed"] else "FAIL"
        print(f"[{item['category']}] {item['id']}: {status} ({item['latency_ms']}ms)")
        for err in item["errors"]:
            print(f"   -> {err}")

    cost_status = "PASS" if cost_check["passed"] else "FAIL"
    print(
        f"[COST] total: {cost_status} "
        f"(~${cost_check['estimated_cost_usd']:.6f} / limit ${cost_check['max_cost_usd']:.6f})"
    )

    latency_status = "PASS" if latency_check["passed"] else "FAIL"
    print(
        f"[LATENCY] max: {latency_status} "
        f"(obs {latency_check['max_observed_ms']}ms / avg {latency_check['avg_latency_ms']}ms / limit {latency_check['max_latency_ms']}ms)"
    )
    for err in latency_check["errors"]:
        print(f"   -> {err}")

    all_passed = (
        all(r["passed"] for r in results)
        and cost_check["passed"]
        and latency_check["passed"]
    )
    verdict = "PASS" if all_passed else "FAIL"
    print(f"\nFINAL VERDICT: {verdict}\n")

    # Save reports (JSON + Markdown) in reports/
    Path("reports").mkdir(exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    report_path = Path("reports") / f"report_{timestamp}.json"
    with open(report_path, "w", encoding="utf-8") as f:
        json.dump(
            {
                "project": config["project"],
                "verdict": verdict,
                "checks": results,
                "cost": cost_check,
                "latency": latency_check,
            },
            f,
            ensure_ascii=False,
            indent=2,
        )

    md_content = generate_markdown_report(
        config["project"], verdict, results, cost_check, latency_check
    )
    diff_md = compare_latest_reports("reports")
    if diff_md:
        md_content = f"{md_content.rstrip()}\n\n{diff_md}\n"
        print(f"\n{diff_md}\n")

    md_path = Path("reports") / f"report_{timestamp}.md"
    latest_md_path = Path("reports") / "latest_report.md"
    md_path.write_text(md_content, encoding="utf-8")
    latest_md_path.write_text(md_content, encoding="utf-8")

    print(f"JSON report saved to: {report_path}")
    print(f"Markdown report saved to: {md_path}")
    dashboard_path = generate_dashboard()
    print(f"HTML dashboard updated at: {dashboard_path}")

    if not all_passed:
        sys.exit(1)


if __name__ == "__main__":
    main()