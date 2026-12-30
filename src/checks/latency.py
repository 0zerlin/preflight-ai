def run_latency_check(results: list, max_latency_ms: int) -> dict:
    """
    Validates whether each call's latency stayed within the limit
    defined in max_latency_ms in config.yaml.
    """
    latencies = [item.get("latency_ms") or 0 for item in results]
    max_observed = max(latencies) if latencies else 0
    avg_latency = round(sum(latencies) / len(latencies), 2) if latencies else 0.0

    errors = []
    for item in results:
        latency = item.get("latency_ms") or 0
        if latency > max_latency_ms:
            errors.append(
                f"{item.get('id', 'unknown')} exceeded limit: {latency}ms > {max_latency_ms}ms."
            )

    return {
        "category": "LATENCY",
        "passed": len(errors) == 0,
        "max_latency_ms": max_latency_ms,
        "max_observed_ms": max_observed,
        "avg_latency_ms": avg_latency,
        "errors": errors,
    }