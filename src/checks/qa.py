import json
import re

from src.checks.security import redact_sensitive_data


def _extract_json_text(text: str) -> str:
    """Strips ```json ... ``` markdown fences if the model included them."""
    stripped = text.strip()
    match = re.search(r"```(?:json)?\s*(.*?)\s*```", stripped, re.DOTALL | re.IGNORECASE)
    if match:
        return match.group(1).strip()
    return stripped


def _format_snippet(text: str, max_length: int = 160) -> str:
    """Normalizes whitespace and truncates response text for error output."""
    normalized = " ".join(text.split())
    if not normalized:
        return "<empty>"
    if len(normalized) <= max_length:
        return normalized
    return f"{normalized[:max_length - 3].rstrip()}..."


def run_qa_check(test_case: dict, result: dict) -> dict:
    """
    Validates basic QA rules:
    - required words (must_contain)
    - forbidden words (must_not_contain)
    - valid JSON output (expect_json)
    """
    raw_response = result.get("response") if isinstance(result, dict) else ""
    response = "" if raw_response is None else str(raw_response)
    response_lower = response.lower()
    errors = []

    for word in test_case.get("must_contain") or []:
        if word.lower() not in response_lower:
            errors.append(f"Missing required word: '{word}'")

    for word in test_case.get("must_not_contain") or []:
        if word.lower() in response_lower:
            errors.append(f"Found forbidden word: '{word}'")

    if test_case.get("expect_json", False):
        candidate = _extract_json_text(response)
        try:
            json.loads(candidate)
        except json.JSONDecodeError:
            errors.append("Response is not valid JSON.")

    if errors:
        safe_snippet = _format_snippet(redact_sensitive_data(response))
        errors.append(f"Response snippet: {safe_snippet}")

    return {
        "id": test_case["id"],
        "category": "QA",
        "passed": len(errors) == 0,
        "errors": errors,
        "response": response,
    }