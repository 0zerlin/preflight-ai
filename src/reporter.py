from datetime import datetime


def generate_markdown_report(project: dict, verdict: str, checks: list, cost: dict) -> str:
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
        "| Categoria | ID | Status | Detalhes |",
        "| :--- | :--- | :---: | :--- |",
    ]

    for item in checks:
        status = "✅ PASSOU" if item["passed"] else "❌ FALHOU"
        details = "; ".join(item["errors"]) if item["errors"] else "OK"
        lines.append(f"| `{item['category']}` | `{item['id']}` | {status} | {details} |")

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

    return "\n".join(lines) + "\n"
