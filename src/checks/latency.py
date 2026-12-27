def run_latency_check(results: list, max_latency_ms: int) -> dict:
    """
    Valida se a latência de cada chamada ficou dentro do limite
    definido em max_latency_ms no config.yaml.
    """
    latencies = [item.get("latency_ms", 0) for item in results]
    max_observed = max(latencies) if latencies else 0
    avg_latency = round(sum(latencies) / len(latencies), 2) if latencies else 0.0

    errors = []
    for item in results:
        latency = item.get("latency_ms", 0)
        if latency > max_latency_ms:
            errors.append(
                f"{item['id']} excedeu o limite: {latency}ms > {max_latency_ms}ms."
            )

    return {
        "category": "LATENCY",
        "passed": len(errors) == 0,
        "max_latency_ms": max_latency_ms,
        "max_observed_ms": max_observed,
        "avg_latency_ms": avg_latency,
        "errors": errors,
    }
