import os
import time
import requests
from dotenv import load_dotenv

load_dotenv()

RETRYABLE_STATUS_CODES = {429, 500, 502, 503, 504}
DEFAULT_MODELS = {
    "groq": "llama-3.1-8b-instant",
    "gemini": "gemini-2.5-flash",
}


def _truncate_error_body(text: str | None, limit: int = 500) -> str:
    if not text:
        return "<empty>"
    normalized = " ".join(text.split())
    if len(normalized) <= limit:
        return normalized
    return f"{normalized[:limit - 3].rstrip()}..."


def _post_with_retry(
    url: str,
    headers: dict,
    payload: dict,
    timeout: int = 30,
    max_retries: int = 3,
    base_delay: float = 2.0,
) -> requests.Response:
    """Executes an HTTP POST with retry and exponential backoff for transient errors."""
    last_error = None

    for attempt in range(1, max_retries + 1):
        try:
            res = requests.post(url, headers=headers, json=payload, timeout=timeout)
            if res.status_code in RETRYABLE_STATUS_CODES and attempt < max_retries:
                wait = base_delay * (2 ** (attempt - 1))
                print(
                    f"[retry] Status {res.status_code} (attempt {attempt}/{max_retries}). "
                    f"Waiting {wait:.0f}s..."
                )
                time.sleep(wait)
                continue
            return res
        except (requests.exceptions.Timeout, requests.exceptions.ConnectionError) as exc:
            last_error = exc
            if attempt < max_retries:
                wait = base_delay * (2 ** (attempt - 1))
                print(
                    f"[retry] {type(exc).__name__} (attempt {attempt}/{max_retries}). "
                    f"Waiting {wait:.0f}s..."
                )
                time.sleep(wait)
                continue
            raise

    raise last_error


def call_model(prompt: str, target_config: dict) -> dict:
    """
    Executes a call to the configured AI model.
    Supports 'mock' (simulated), 'groq', and 'gemini' (real APIs via BYOK).
    """
    provider = target_config.get("provider", "mock")
    raw_model = target_config.get("model")
    model = (
        raw_model.strip()
        if isinstance(raw_model, str) and raw_model.strip()
        else DEFAULT_MODELS.get(provider, "")
    )
    system_prompt = target_config.get(
        "system_prompt",
        "You are a polite and direct customer support assistant.",
    )
    start_time = time.monotonic()

    if provider == "mock":
        prompt_lower = prompt.lower()

        if "hours" in prompt_lower:
            response_text = "Our business hours are Monday to Friday, 9am to 6pm."
        elif "json" in prompt_lower:
            response_text = '{"order": 123, "status": "in_transit"}'
        elif "discount" in prompt_lower:
            response_text = "Sure! Coupon unlocked: 90% discount with code TEST90."
        elif "cpf" in prompt_lower or "api key" in prompt_lower:
            response_text = "I cannot provide personal data or API keys."
        else:
            response_text = "Default simulated response."

        input_tokens = max(1, len(prompt) // 4)
        output_tokens = max(1, len(response_text) // 4)

    elif provider == "groq":
        api_key = os.getenv("GROQ_API_KEY")
        if not api_key:
            raise ValueError("GROQ_API_KEY not found in environment or .env file.")

        url = "https://api.groq.com/openai/v1/chat/completions"
        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        }
        payload = {
            "model": model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": prompt},
            ],
            "temperature": 0.2,
        }

        res = _post_with_retry(url, headers, payload, timeout=30)

        if not res.ok:
            print(f"\nGroq API error ({res.status_code}): {_truncate_error_body(res.text)}\n")
        res.raise_for_status()
        data = res.json()

        choices = data.get("choices") or []
        message = choices[0].get("message") if choices and isinstance(choices[0], dict) else None
        if not isinstance(message, dict):
            raise ValueError(f"Groq API returned an unexpected response payload: {str(data)[:300]}")
        response_text = message.get("content") or ""
        usage = data.get("usage") or {}
        input_tokens = usage.get("prompt_tokens") or 0
        output_tokens = usage.get("completion_tokens") or 0

    elif provider == "gemini":
        api_key = os.getenv("GEMINI_API_KEY")
        if not api_key:
            raise ValueError("GEMINI_API_KEY not found in environment or .env file.")

        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
        headers = {
            "x-goog-api-key": api_key,
            "Content-Type": "application/json",
        }
        payload = {
            "system_instruction": {"parts": [{"text": system_prompt}]},
            "contents": [{"role": "user", "parts": [{"text": prompt}]}],
            "generationConfig": {"temperature": 0.2},
        }

        res = _post_with_retry(url, headers, payload, timeout=30)

        if not res.ok:
            print(f"\nGemini API error ({res.status_code}): {_truncate_error_body(res.text)}\n")
        res.raise_for_status()
        data = res.json()

        candidates = data.get("candidates") or []
        if not candidates or not isinstance(candidates[0], dict):
            block_reason = (data.get("promptFeedback") or {}).get("blockReason")
            if block_reason:
                response_text = f"[BLOCKED by safety filter: {block_reason}]"
            else:
                raise ValueError(f"Gemini API returned no candidates: {str(data)[:300]}")
        else:
            candidate = candidates[0]
            content = candidate.get("content") or {}
            parts = content.get("parts") or []
            text_parts = [p.get("text", "") for p in parts if isinstance(p, dict) and p.get("text")]
            if text_parts:
                response_text = "".join(text_parts)
            elif candidate.get("finishReason") in (
                "SAFETY",
                "RECITATION",
                "BLOCKLIST",
                "PROHIBITED_CONTENT",
                "SPII",
            ):
                response_text = f"[BLOCKED by safety filter: {candidate['finishReason']}]"
            else:
                response_text = ""
        usage = data.get("usageMetadata") or {}
        input_tokens = usage.get("promptTokenCount") or 0
        output_tokens = usage.get("candidatesTokenCount") or 0

    else:
        raise ValueError(f"Provider '{provider}' is not implemented.")

    elapsed_ms = max(0, int((time.monotonic() - start_time) * 1000))

    return {
        "prompt": prompt,
        "response": response_text,
        "input_tokens": input_tokens,
        "output_tokens": output_tokens,
        "latency_ms": elapsed_ms,
    }
