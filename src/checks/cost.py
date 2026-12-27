def run_cost_check(total_input_tokens: int, total_output_tokens: int, pricing: dict, max_cost_usd: float) -> dict:
    """
    Calcula o custo estimado total da execução em dólares (USD)
    e compara com o teto definido no config.yaml.
    """
    input_cost = (total_input_tokens / 1_000_000) * pricing.get("input_per_1m_usd", 0.0)
    output_cost = (total_output_tokens / 1_000_000) * pricing.get("output_per_1m_usd", 0.0)
    total_cost = input_cost + output_cost

    passed = total_cost <= max_cost_usd
    errors = []
    if not passed:
        errors.append(
            f"Custo (${total_cost:.6f}) ultrapassou o teto permitido (${max_cost_usd:.6f})."
        )

    return {
        "category": "COST",
        "passed": passed,
        "input_tokens": total_input_tokens,
        "output_tokens": total_output_tokens,
        "estimated_cost_usd": round(total_cost, 6),
        "max_cost_usd": max_cost_usd,
        "errors": errors,
    }