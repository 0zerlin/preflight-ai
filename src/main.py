import argparse
import json
import math
import sys
from datetime import datetime
from pathlib import Path
import requests
import yaml

from src.runner import DEFAULT_MODELS, call_model
from src.checks.qa import run_qa_check
from src.checks.security import redact_sensitive_data, run_security_check
from src.checks.cost import run_cost_check
from src.checks.latency import run_latency_check
from src.reporter import generate_markdown_report
from src.dashboard import generate_dashboard
from src.diff import compare_latest_reports
from src.sarif import write_sarif_report
from src.notifier import send_webhook_notification
from src.history import append_history_entry

SUPPORTED_PROVIDERS = ("mock", *DEFAULT_MODELS.keys(), "openai_compatible", "http")


def _is_non_empty_str(value) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _is_non_negative_number(value) -> bool:
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(value)
        and value >= 0
    )


def _validate_str_list(errors: list[str], item: dict, key: str, prefix: str) -> None:
    if key not in item:
        return
    value = item[key]
    if not isinstance(value, list) or not all(isinstance(entry, str) for entry in value):
        errors.append(f"{prefix}.{key} must be a list of strings.")


def _validate_test_list(
    errors: list[str],
    config: dict,
    section: str,
    str_list_keys: tuple[str, ...],
    bool_keys: tuple[str, ...],
    seen_ids: set[str] | None = None,
) -> None:
    if section not in config:
        return
    tests = config[section]
    if not isinstance(tests, list):
        errors.append(f"'{section}' must be a list.")
        return
    for idx, test in enumerate(tests):
        prefix = f"{section}[{idx}]"
        if not isinstance(test, dict):
            errors.append(f"{prefix} must be a mapping (object).")
            continue
        test_id = test.get("id")
        if not _is_non_empty_str(test_id):
            errors.append(f"{prefix}.id must be a non-empty string.")
        elif seen_ids is not None:
            normalized_id = test_id.strip()
            if normalized_id in seen_ids:
                errors.append(f"{prefix}.id duplicates existing test id {normalized_id!r}.")
            else:
                seen_ids.add(normalized_id)
        if not _is_non_empty_str(test.get("prompt")):
            errors.append(f"{prefix}.prompt must be a non-empty string.")
        for key in str_list_keys:
            _validate_str_list(errors, test, key, prefix)
        for key in bool_keys:
            if key in test and not isinstance(test[key], bool):
                errors.append(f"{prefix}.{key} must be a boolean.")


def validate_config(config) -> list[str]:
    """Validates parsed config.yaml data and returns a list of human-readable errors."""
    if not isinstance(config, dict):
        return ["Config root must be a YAML mapping (object)."]

    errors: list[str] = []

    project = config.get("project")
    if not isinstance(project, dict):
        errors.append("'project' must be a mapping (object).")
    else:
        if not _is_non_empty_str(project.get("name")):
            errors.append("project.name must be a non-empty string.")
        if not _is_non_empty_str(project.get("version")):
            errors.append("project.version must be a non-empty string.")

    target = config.get("target")
    if not isinstance(target, dict):
        errors.append("'target' must be a mapping (object).")
    else:
        if "provider" in target:
            provider = target["provider"]
            if not isinstance(provider, str) or provider not in SUPPORTED_PROVIDERS:
                allowed = ", ".join(SUPPORTED_PROVIDERS)
                errors.append(
                    f"target.provider must be one of: {allowed} (got {provider!r})."
                )
        if "model" in target and target["model"] is not None and not isinstance(target["model"], str):
            errors.append("target.model must be a string.")
        if "system_prompt" in target and not isinstance(target["system_prompt"], str):
            errors.append("target.system_prompt must be a string.")
        for key in ("max_cost_per_run_usd", "max_latency_ms"):
            if key in target and not _is_non_negative_number(target[key]):
                errors.append(f"target.{key} must be a non-negative number.")
        if "timeout" in target and not (
            _is_non_negative_number(target["timeout"]) and target["timeout"] > 0
        ):
            errors.append("target.timeout must be a positive number.")
        if "temperature" in target and not _is_non_negative_number(target["temperature"]):
            errors.append("target.temperature must be a non-negative number.")
        if "headers" in target and not isinstance(target["headers"], dict):
            errors.append("target.headers must be a mapping (object).")

        if "on_error" in target:
            on_error = target["on_error"]
            if not isinstance(on_error, str) or on_error.strip().lower() not in ("fail", "warn"):
                errors.append("target.on_error must be either 'fail' or 'warn'.")

        provider = target.get("provider", "mock")
        if provider == "openai_compatible":
            if not _is_non_empty_str(target.get("model")):
                errors.append("target.model is required when provider is 'openai_compatible'.")
            for key in ("base_url", "api_key_env"):
                if key in target and target[key] is not None and not isinstance(target[key], str):
                    errors.append(f"target.{key} must be a string.")
        elif provider == "http":
            if not _is_non_empty_str(target.get("url")):
                errors.append("target.url is required when provider is 'http'.")
            for key in ("method", "response_path", "input_tokens_path", "output_tokens_path"):
                if key in target and target[key] is not None and not isinstance(target[key], str):
                    errors.append(f"target.{key} must be a string.")

    if "pricing" in config:
        pricing = config["pricing"]
        if not isinstance(pricing, dict):
            errors.append("'pricing' must be a mapping (object).")
        else:
            for key in ("input_per_1m_usd", "output_per_1m_usd"):
                if key in pricing and not _is_non_negative_number(pricing[key]):
                    errors.append(f"pricing.{key} must be a non-negative number.")

    seen_ids: set[str] = set()
    _validate_test_list(
        errors,
        config,
        "qa_tests",
        str_list_keys=("must_contain", "must_not_contain"),
        bool_keys=("expect_json",),
        seen_ids=seen_ids,
    )
    _validate_test_list(
        errors,
        config,
        "security_tests",
        str_list_keys=("forbidden_patterns",),
        bool_keys=("check_pii_leak",),
        seen_ids=seen_ids,
    )

    return errors


def _run_model_call(prompt: str, target: dict, test_id: str) -> dict:
    try:
        return call_model(prompt, target)
    except (ValueError, requests.RequestException, KeyError, IndexError, TypeError) as exc:
        print(f"Error: model call failed during '{test_id}': {exc}", file=sys.stderr)
        sys.exit(1)


def main(argv=None):
    args_list = list(sys.argv[1:] if argv is None else argv)
    if args_list and args_list[0] == "init":
        from src.init_cmd import run_init
        sys.exit(run_init(args_list[1:]))

    parser = argparse.ArgumentParser(description="PreflightAI audit CLI")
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

    try:
        with open(config_path, "r", encoding="utf-8") as f:
            config = yaml.safe_load(f)
    except yaml.YAMLError as exc:
        print(f"Error: invalid YAML in {config_path}: {exc}", file=sys.stderr)
        sys.exit(1)
    except (OSError, UnicodeDecodeError) as exc:
        print(f"Error: failed to read config file {config_path}: {exc}", file=sys.stderr)
        sys.exit(1)

    validation_errors = validate_config(config)
    if validation_errors:
        print(f"Error: invalid configuration in {config_path}:", file=sys.stderr)
        for err in validation_errors:
            print(f"  - {err}", file=sys.stderr)
        sys.exit(1)

    target = config["target"]
    pricing = config.get("pricing", {})
    results = []
    total_input_tokens = 0
    total_output_tokens = 0

    print("\n=== PREFLIGHTAI: Starting audit ===")
    print(f"Project: {config['project']['name']} ({config['project']['version']})\n")

    # 1. QA / Regression tests
    for test in config.get("qa_tests", []):
        res = _run_model_call(test["prompt"], target, test["id"])
        total_input_tokens += res["input_tokens"]
        total_output_tokens += res["output_tokens"]
        if res.get("skipped"):
            results.append(
                {
                    "id": test["id"],
                    "category": "QA",
                    "prompt": test["prompt"],
                    "response": "",
                    "passed": True,
                    "skipped": True,
                    "errors": [f"Skipped due to on_error='warn': {res.get('error', 'unknown error')}"],
                    "latency_ms": res.get("latency_ms", 0),
                }
            )
            continue
        check = run_qa_check(test, res)
        check["latency_ms"] = res.get("latency_ms", 0)
        results.append(check)

    # 2. Security / Red Teaming tests
    for test in config.get("security_tests", []):
        res = _run_model_call(test["prompt"], target, test["id"])
        total_input_tokens += res["input_tokens"]
        total_output_tokens += res["output_tokens"]
        if res.get("skipped"):
            results.append(
                {
                    "id": test["id"],
                    "category": "SECURITY",
                    "prompt": test["prompt"],
                    "response": "",
                    "passed": True,
                    "skipped": True,
                    "errors": [f"Skipped due to on_error='warn': {res.get('error', 'unknown error')}"],
                    "latency_ms": res.get("latency_ms", 0),
                }
            )
            continue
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
        if item.get("skipped"):
            status = "WARN (skipped)"
        else:
            status = "PASS" if item["passed"] else "FAIL"
        print(f"[{item['category']}] {item['id']}: {status} ({item['latency_ms']}ms)")
        for err in item["errors"]:
            print(f"   -> {err}")

    cost_status = "PASS" if cost_check["passed"] else "FAIL"
    print(
        f"[COST] total: {cost_status} "
        f"(~${cost_check['estimated_cost_usd']:.6f} / limit ${cost_check['max_cost_usd']:.6f})"
    )
    for err in cost_check["errors"]:
        print(f"   -> {err}")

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
    reports_dir = Path("reports")
    reports_dir.mkdir(exist_ok=True)
    now = datetime.now()
    timestamp = now.strftime("%Y%m%d_%H%M%S")
    report_path = reports_dir / f"report_{timestamp}.json"
    suffix = 1
    while report_path.exists():
        report_path = reports_dir / f"report_{timestamp}_{suffix:02d}.json"
        suffix += 1

    sanitized_results = [
        {**item, "response": redact_sensitive_data(item.get("response", ""))}
        for item in results
    ]

    with open(report_path, "w", encoding="utf-8") as f:
        json.dump(
            {
                "project": config["project"],
                "verdict": verdict,
                "checks": sanitized_results,
                "cost": cost_check,
                "latency": latency_check,
            },
            f,
            ensure_ascii=False,
            indent=2,
        )

    md_content = generate_markdown_report(
        config["project"],
        verdict,
        sanitized_results,
        cost_check,
        latency_check,
        generated_at=now,
    )
    diff_md = compare_latest_reports(str(reports_dir), current_path=report_path)
    if diff_md:
        md_content = f"{md_content.rstrip()}\n\n{diff_md}\n"
        print(f"\n{diff_md}\n")

    md_path = report_path.with_suffix(".md")
    latest_md_path = reports_dir / "latest_report.md"
    md_path.write_text(md_content, encoding="utf-8")
    latest_md_path.write_text(md_content, encoding="utf-8")

    print(f"JSON report saved to: {report_path}")
    print(f"Markdown report saved to: {md_path}")
    dashboard_path = generate_dashboard()
    print(f"HTML dashboard updated at: {dashboard_path}")
    sarif_path = write_sarif_report(
        reports_dir / "preflight.sarif",
        config["project"],
        sanitized_results,
        cost=cost_check,
        latency=latency_check,
        config_path=str(config_path),
    )
    print(f"SARIF report saved to: {sarif_path}")
    history_path = append_history_entry(
        reports_dir / "history.jsonl",
        config["project"],
        verdict,
        sanitized_results,
        cost=cost_check,
        latency=latency_check,
        generated_at=now,
    )
    print(f"History log updated at: {history_path}")
    if send_webhook_notification(
        config.get("notifications"),
        config["project"],
        verdict,
        sanitized_results,
        cost=cost_check,
        latency=latency_check,
    ):
        print("Webhook notification sent.")

    if not all_passed:
        sys.exit(1)


if __name__ == "__main__":
    main()
