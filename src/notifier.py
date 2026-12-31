import json
import urllib.error
import urllib.request
from typing import Any


def build_notification_payload(
    webhook_url: str,
    project: dict[str, Any],
    verdict: str,
    checks: list[dict[str, Any]],
    cost: dict[str, Any] | None = None,
    latency: dict[str, Any] | None = None,
) -> dict[str, Any]:
    name = project.get("name", "preflight-ai")
    version = project.get("version", "")
    header = f"PreflightAI [{verdict}] - {name} ({version})" if version else f"PreflightAI [{verdict}] - {name}"

    failed_ids = [str(c.get("id", "unknown")) for c in checks if not c.get("passed", True)]
    lines = [header]
    if failed_ids:
        lines.append(f"Failed checks: {', '.join(failed_ids)}")
    if cost:
        est = cost.get("estimated_cost_usd", 0.0)
        cap = cost.get("max_cost_usd", cost.get("max_cost_per_run_usd", 0.0))
        lines.append(f"Cost: ~${float(est):.6f} / limit ${float(cap):.6f}")
    if latency:
        max_obs = latency.get("max_observed_ms", 0)
        limit_ms = latency.get("max_latency_ms", 0)
        lines.append(f"Latency max: {max_obs}ms / limit {limit_ms}ms")

    text = "\n".join(lines)
    if "discord.com/api/webhooks" in webhook_url or "discordapp.com/api/webhooks" in webhook_url:
        return {"content": text}
    return {"text": text}


def send_webhook_notification(
    notifications_cfg: dict[str, Any] | None,
    project: dict[str, Any],
    verdict: str,
    checks: list[dict[str, Any]],
    cost: dict[str, Any] | None = None,
    latency: dict[str, Any] | None = None,
    timeout: int = 10,
) -> bool:
    if not notifications_cfg:
        return False

    webhook_url = str(notifications_cfg.get("webhook_url", "")).strip()
    if not webhook_url:
        return False

    notify_on = str(notifications_cfg.get("notify_on", "fail")).lower()
    if notify_on == "fail" and verdict == "PASS":
        return False

    payload = build_notification_payload(
        webhook_url=webhook_url,
        project=project,
        verdict=verdict,
        checks=checks,
        cost=cost,
        latency=latency,
    )
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        webhook_url,
        data=data,
        headers={"Content-Type": "application/json", "User-Agent": "PreflightAI/1.1"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return 200 <= getattr(resp, "status", 200) < 300
    except (urllib.error.URLError, TimeoutError, OSError):
        return False
