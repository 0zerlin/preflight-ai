import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def build_history_entry(
    project: dict[str, Any],
    verdict: str,
    checks: list[dict[str, Any]],
    cost: dict[str, Any] | None = None,
    latency: dict[str, Any] | None = None,
    generated_at: datetime | None = None,
    branch: str | None = None,
    commit_sha: str | None = None,
) -> dict[str, Any]:
    ts = (generated_at or datetime.now(timezone.utc)).isoformat()
    passed_count = sum(1 for c in checks if c.get("passed", True))
    failed_count = len(checks) - passed_count

    return {
        "timestamp": ts,
        "project": str(project.get("name", "preflight-ai")),
        "version": str(project.get("version", "")),
        "branch": branch or os.environ.get("GITHUB_REF_NAME") or "local",
        "commit": commit_sha or os.environ.get("GITHUB_SHA") or "local",
        "verdict": verdict,
        "checks_total": len(checks),
        "checks_passed": passed_count,
        "checks_failed": failed_count,
        "estimated_cost_usd": float(cost.get("estimated_cost_usd", 0.0)) if cost else 0.0,
        "max_observed_ms": float(latency.get("max_observed_ms", 0.0)) if latency else 0.0,
        "avg_latency_ms": float(latency.get("avg_latency_ms", 0.0)) if latency else 0.0,
    }


def append_history_entry(
    history_path: str | Path,
    project: dict[str, Any],
    verdict: str,
    checks: list[dict[str, Any]],
    cost: dict[str, Any] | None = None,
    latency: dict[str, Any] | None = None,
    generated_at: datetime | None = None,
    branch: str | None = None,
    commit_sha: str | None = None,
) -> Path:
    path = Path(history_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    entry = build_history_entry(
        project=project,
        verdict=verdict,
        checks=checks,
        cost=cost,
        latency=latency,
        generated_at=generated_at,
        branch=branch,
        commit_sha=commit_sha,
    )
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")
    return path


def load_history(history_path: str | Path) -> list[dict[str, Any]]:
    path = Path(history_path)
    if not path.is_file():
        return []
    entries: list[dict[str, Any]] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            entries.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    return entries
