from datetime import datetime


def generate_markdown_report(
    project: dict,
    verdict: str,
    checks: list,
    cost: dict,
    latency: dict | None = None,
) -> str:
    icon = "✅" if verdict == "APROVADO" else "❌"
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    lines = [
        f"## {icon} Preflight-AI Report — `{verdict}`",
        "",
        f"**Projeto:** {project['name']} (`{project['version']}`)  ",
        f"**Gerado em:** {timestamp}",
        "",
        "### Checks (QA & Segurança)",
        "",
        "| Categoria | ID | Status | Latência | Detalhes |",
        "| :--- | :--- | :---: | :---: | :--- |",
    ]

    for item in checks:
        status = "✅ PASSOU" if item["passed"] else "❌ FALHOU"
        item_latency = f"`{item.get('latency_ms', 0)}ms`"
        details = "; ".join(item["errors"]) if item["errors"] else "OK"
        lines.append(
            f"| `{item['category']}` | `{item['id']}` | {status} | {item_latency} | {details} |"
        )

    cost_status = "✅ PASSOU" if cost["passed"] else "❌ FALHOU"
    lines.extend([
        "",
        "### Custo (FinOps)",
        "",
        "| Métrica | Valor |",
        "| :--- | :--- |",
        f"| Status | {cost_status} |",
        f"| Tokens de entrada | `{cost['input_tokens']}` |",
        f"| Tokens de saída | `{cost['output_tokens']}` |",
        f"| Custo estimado | `${cost['estimated_cost_usd']:.6f}` |",
        f"| Teto permitido | `${cost['max_cost_usd']:.6f}` |",
    ])

    if cost["errors"]:
        lines.append("")
        for err in cost["errors"]:
            lines.append(f"> ⚠️ {err}")

    if latency is not None:
        latency_status = "✅ PASSOU" if latency["passed"] else "❌ FALHOU"
        lines.extend([
            "",
            "### Latência (Performance)",
            "",
            "| Métrica | Valor |",
            "| :--- | :--- |",
            f"| Status | {latency_status} |",
            f"| Média | `{latency['avg_latency_ms']}ms` |",
            f"| Máxima observada | `{latency['max_observed_ms']}ms` |",
            f"| Teto permitido | `{latency['max_latency_ms']}ms` |",
        ])

        if latency["errors"]:
            lines.append("")
            for err in latency["errors"]:
                lines.append(f"> ⚠️ {err}")

    return "\n".join(lines) + "\n"
