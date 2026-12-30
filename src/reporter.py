from datetime import datetime


def _escape_table_cell(text: str) -> str:
    """Normalizes whitespace and escapes pipes so Markdown tables stay intact."""
    return " ".join(text.split()).replace("|", r"\|")


def generate_markdown_report(
    project: dict,
    verdict: str,
    checks: list,
    cost: dict,
    latency: dict | None = None,
    generated_at: datetime | None = None,
) -> str:
    icon = "✅" if verdict == "PASS" else "❌"
    timestamp = (generated_at or datetime.now()).strftime("%Y-%m-%d %H:%M:%S")

    lines = [
        f"## {icon} PreflightAI Report — `{verdict}`",
        "",
        f"**Project:** {project['name']} (`{project['version']}`)  ",
        f"**Generated at:** {timestamp}",
        "",
        "### Checks (QA & Security)",
        "",
        "| Category | ID | Status | Latency | Details |",
        "| :--- | :--- | :---: | :---: | :--- |",
    ]

    for item in checks:
        status = "✅ PASS" if item["passed"] else "❌ FAIL"
        item_latency = f"`{item.get('latency_ms', 0)}ms`"
        details = (
            "; ".join(_escape_table_cell(err) for err in item["errors"])
            if item["errors"]
            else "OK"
        )
        lines.append(
            f"| `{item['category']}` | `{item['id']}` | {status} | {item_latency} | {details} |"
        )

    cost_status = "✅ PASS" if cost["passed"] else "❌ FAIL"
    lines.extend([
        "",
        "### Cost (FinOps)",
        "",
        "| Metric | Value |",
        "| :--- | :--- |",
        f"| Status | {cost_status} |",
        f"| Input tokens | `{cost['input_tokens']}` |",
        f"| Output tokens | `{cost['output_tokens']}` |",
        f"| Estimated cost | `${cost['estimated_cost_usd']:.6f}` |",
        f"| Allowed limit | `${cost['max_cost_usd']:.6f}` |",
    ])

    if cost["errors"]:
        lines.append("")
        for err in cost["errors"]:
            lines.append(f"> ⚠️ {err}")

    if latency is not None:
        latency_status = "✅ PASS" if latency["passed"] else "❌ FAIL"
        lines.extend([
            "",
            "### Latency (Performance)",
            "",
            "| Metric | Value |",
            "| :--- | :--- |",
            f"| Status | {latency_status} |",
            f"| Average | `{latency['avg_latency_ms']}ms` |",
            f"| Max observed | `{latency['max_observed_ms']}ms` |",
            f"| Allowed limit | `{latency['max_latency_ms']}ms` |",
        ])

        if latency["errors"]:
            lines.append("")
            for err in latency["errors"]:
                lines.append(f"> ⚠️ {err}")

    return "\n".join(lines) + "\n"