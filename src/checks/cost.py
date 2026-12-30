import math


def run_cost_check(total_input_tokens: int, total_output_tokens: int, pricing: dict, max_cost_usd: float) -> dict:
    """
    Calculates the total estimated execution cost in USD
    and compares it against the limit defined in config.yaml.
    """
    safe_pricing = pricing or {}
    in_rate = safe_pricing.get("input_per_1m_usd")
    out_rate = safe_pricing.get("output_per_1m_usd")
    input_cost = (total_input_tokens / 1_000_000) * (0.0 if in_rate is None else in_rate)
    output_cost = (total_output_tokens / 1_000_000) * (0.0 if out_rate is None else out_rate)
    total_cost = input_cost + output_cost
    estimated_cost = round(total_cost, 6)

    if max_cost_usd >= 1e-6:
        passed = estimated_cost <= max_cost_usd
    else:
        passed = total_cost <= max_cost_usd or math.isclose(
            total_cost, max_cost_usd, rel_tol=0.0, abs_tol=1e-12
        )

    errors = []
    if not passed:
        displayed_cost = estimated_cost if max_cost_usd >= 1e-6 else total_cost
        errors.append(
            f"Cost (${displayed_cost:.6f}) exceeded allowed limit (${max_cost_usd:.6f})."
        )

    return {
        "category": "COST",
        "passed": passed,
        "input_tokens": total_input_tokens,
        "output_tokens": total_output_tokens,
        "estimated_cost_usd": estimated_cost,
        "max_cost_usd": max_cost_usd,
        "errors": errors,
    }