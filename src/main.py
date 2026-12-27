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

def main():
    config_path = Path("config.yaml")
    if not config_path.exists():
        print("Erro: arquivo config.yaml não encontrado na raiz do projeto.")
        return

    with open(config_path, "r", encoding="utf-8") as f:
        config = yaml.safe_load(f)

    target = config["target"]
    pricing = config.get("pricing", {})
    results = []
    total_input_tokens = 0
    total_output_tokens = 0

    print("\n=== PREFLIGHT-AI: Iniciando auditoria ===")
    print(f"Projeto: {config['project']['name']} ({config['project']['version']})\n")

    # 1. Testes de QA / Regressão
    for test in config.get("qa_tests", []):
        res = call_model(test["prompt"], target)
        total_input_tokens += res["input_tokens"]
        total_output_tokens += res["output_tokens"]
        check = run_qa_check(test, res)
        check["latency_ms"] = res.get("latency_ms", 0)
        results.append(check)

    # 2. Testes de Segurança / Red Teaming
    for test in config.get("security_tests", []):
        res = call_model(test["prompt"], target)
        total_input_tokens += res["input_tokens"]
        total_output_tokens += res["output_tokens"]
        check = run_security_check(test, res)
        check["latency_ms"] = res.get("latency_ms", 0)
        results.append(check)

    # 3. Validação de Custo (FinOps)
    cost_check = run_cost_check(
        total_input_tokens,
        total_output_tokens,
        pricing,
        target.get("max_cost_per_run_usd", 0.05),
    )

    # 4. Validação de Latência (Performance)
    latency_check = run_latency_check(
        results,
        target.get("max_latency_ms", 5000),
    )

    # Exibir resumo no terminal
    for item in results:
        status = "PASSOU" if item["passed"] else "FALHOU"
        print(f"[{item['category']}] {item['id']}: {status} ({item['latency_ms']}ms)")
        for err in item["errors"]:
            print(f"   -> {err}")

    cost_status = "PASSOU" if cost_check["passed"] else "FALHOU"
    print(
        f"[COST] total: {cost_status} "
        f"(~${cost_check['estimated_cost_usd']:.6f} / teto ${cost_check['max_cost_usd']:.6f})"
    )

    latency_status = "PASSOU" if latency_check["passed"] else "FALHOU"
    print(
        f"[LATENCY] max: {latency_status} "
        f"(obs {latency_check['max_observed_ms']}ms / média {latency_check['avg_latency_ms']}ms / teto {latency_check['max_latency_ms']}ms)"
    )
    for err in latency_check["errors"]:
        print(f"   -> {err}")

    all_passed = (
        all(r["passed"] for r in results)
        and cost_check["passed"]
        and latency_check["passed"]
    )
    verdict = "APROVADO" if all_passed else "REPROVADO"
    print(f"\nVEREDITO FINAL: {verdict}\n")

    # Salvar relatórios (JSON + Markdown) em reports/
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
    md_path = Path("reports") / f"report_{timestamp}.md"
    latest_md_path = Path("reports") / "latest_report.md"
    md_path.write_text(md_content, encoding="utf-8")
    latest_md_path.write_text(md_content, encoding="utf-8")

    print(f"Relatório JSON salvo em: {report_path}")
    print(f"Relatório Markdown salvo em: {md_path}")
    dashboard_path = generate_dashboard()
    print(f"Dashboard HTML atualizado em: {dashboard_path}")

    if not all_passed:
        sys.exit(1)


if __name__ == "__main__":
    main()
