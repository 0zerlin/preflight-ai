import json
from pathlib import Path


def load_json_report(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def compute_diff(current: dict, baseline: dict) -> dict:
    cur_cost = float(current.get("cost", {}).get("estimated_cost_usd", 0.0) or 0.0)
    base_cost = float(baseline.get("cost", {}).get("estimated_cost_usd", 0.0) or 0.0)
    cost_delta = cur_cost - base_cost
    cost_pct = ((cost_delta / base_cost) * 100.0) if base_cost > 0 else None

    cur_lat = float(current.get("latency", {}).get("avg_latency_ms", 0.0) or 0.0)
    base_lat = float(baseline.get("latency", {}).get("avg_latency_ms", 0.0) or 0.0)
    lat_delta = cur_lat - base_lat
    lat_pct = ((lat_delta / base_lat) * 100.0) if base_lat > 0 else None

    cur_checks = {c.get("id"): bool(c.get("passed")) for c in current.get("checks", [])}
    base_checks = {c.get("id"): bool(c.get("passed")) for c in baseline.get("checks", [])}

    regressed = sorted(cid for cid, ok in cur_checks.items() if not ok and base_checks.get(cid) is True)
    fixed = sorted(cid for cid, ok in cur_checks.items() if ok and base_checks.get(cid) is False)

    return {
        "baseline_verdict": baseline.get("verdict", "UNKNOWN"),
        "current_verdict": current.get("verdict", "UNKNOWN"),
        "cost": {
            "baseline_usd": base_cost,
            "current_usd": cur_cost,
            "delta_usd": cost_delta,
            "delta_pct": cost_pct,
        },
        "latency": {
            "baseline_ms": base_lat,
            "current_ms": cur_lat,
            "delta_ms": lat_delta,
            "delta_pct": lat_pct,
        },
        "regressed_checks": regressed,
        "fixed_checks": fixed,
    }


def _fmt_pct(pct: float | None) -> str:
    if pct is None:
        return "n/a"
    rounded = round(pct, 1)
    if rounded == 0:
        return "0.0%"
    sign = "+" if rounded > 0 else ""
    return f"{sign}{rounded:.1f}%"


def _fmt_usd_delta(delta: float) -> str:
    rounded = round(delta, 6)
    if rounded == 0:
        return "$0.000000"
    sign = "+" if rounded > 0 else "-"
    return f"{sign}${abs(rounded):.6f}"


def _fmt_ms_delta(delta: float) -> str:
    rounded = round(delta, 1)
    if rounded == 0:
        return "0.0ms"
    sign = "+" if rounded > 0 else ""
    return f"{sign}{rounded:.1f}ms"


def format_diff_markdown(diff: dict, baseline_name: str = "previous run") -> str:
    c = diff["cost"]
    lat = diff["latency"]

    lines = [
        f"### Regression Diff (vs `{baseline_name}`)",
        "",
        "| Metric | Baseline | Current | Delta |",
        "| :--- | ---: | ---: | ---: |",
        f"| **Cost (USD)** | `${c['baseline_usd']:.6f}` | `${c['current_usd']:.6f}` | `{_fmt_usd_delta(c['delta_usd'])}` ({_fmt_pct(c['delta_pct'])}) |",
        f"| **Avg Latency** | `{lat['baseline_ms']:.1f}ms` | `{lat['current_ms']:.1f}ms` | `{_fmt_ms_delta(lat['delta_ms'])}` ({_fmt_pct(lat['delta_pct'])}) |",
        "",
    ]

    if diff["regressed_checks"]:
        lines.append(f"- **Regressed:** {', '.join(f'`{x}`' for x in diff['regressed_checks'])}")
    if diff["fixed_checks"]:
        lines.append(f"- **Fixed:** {', '.join(f'`{x}`' for x in diff['fixed_checks'])}")
    if not diff["regressed_checks"] and not diff["fixed_checks"]:
        lines.append("- **Checks:** No status changes compared to baseline.")

    return "\n".join(lines)


def compare_latest_reports(reports_dir: str = "reports") -> str | None:
    files = sorted(Path(reports_dir).glob("report_*.json"), reverse=True)
    if len(files) < 2:
        return None
    current = load_json_report(files[0])
    baseline = load_json_report(files[1])
    diff = compute_diff(current, baseline)
    return format_diff_markdown(diff, baseline_name=files[1].name)


if __name__ == "__main__":
    output = compare_latest_reports()
    if output:
        print(output)
    else:
        print("At least 2 report_*.json files are required in reports/ to compute a diff.")