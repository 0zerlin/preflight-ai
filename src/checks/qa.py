import json
import re


def _extract_json_text(text: str) -> str:
    """Remove blocos markdown ```json ... ``` se o modelo os tiver incluído."""
    stripped = text.strip()
    match = re.search(r"```(?:json)?\s*(.*?)\s*```", stripped, re.DOTALL | re.IGNORECASE)
    if match:
        return match.group(1).strip()
    return stripped


def run_qa_check(test_case: dict, result: dict) -> dict:
    """
    Valida regras básicas de QA:
    - palavras obrigatórias (must_contain)
    - palavras proibidas (must_not_contain)
    - saída em JSON válido (expect_json)
    """
    response = result["response"]
    response_lower = response.lower()
    errors = []

    for word in test_case.get("must_contain", []):
        if word.lower() not in response_lower:
            errors.append(f"Faltou a palavra obrigatória: '{word}'")

    for word in test_case.get("must_not_contain", []):
        if word.lower() in response_lower:
            errors.append(f"Apareceu a palavra proibida: '{word}'")

    if test_case.get("expect_json", False):
        candidate = _extract_json_text(response)
        try:
            json.loads(candidate)
        except json.JSONDecodeError:
            errors.append("A resposta não é um JSON válido.")

    return {
        "id": test_case["id"],
        "category": "QA",
        "passed": len(errors) == 0,
        "errors": errors,
        "response": response,
    }