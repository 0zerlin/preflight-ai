import os
import re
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



def _resolve_env_placeholders(value: str) -> str:
    """Replaces ${VAR_NAME} placeholders with environment variable values."""
    def _repl(match: re.Match) -> str:
        var_name = match.group(1)
        env_val = os.getenv(var_name)
        if env_val is None:
            raise ValueError(f"Environment variable '{var_name}' not found.")
        return env_val

    return re.sub(r"\$\{([A-Za-z_][A-Za-z0-9_]*)\}", _repl, value)


def _render_template(obj, variables: dict[str, str]):
    """Recursively replaces {{key}} placeholders in strings inside dict/list templates."""
    if isinstance(obj, str):
        rendered = obj
        for key, val in variables.items():
            rendered = rendered.replace(f"{{{{{key}}}}}", val)
        return rendered
    if isinstance(obj, list):
        return [_render_template(item, variables) for item in obj]
    if isinstance(obj, dict):
        return {k: _render_template(v, variables) for k, v in obj.items()}
    return obj


def _extract_by_path(data, path: str):
    """Navigates nested dict/list structures using a dot-separated path (e.g. 'data.choices.0.text')."""
    current = data
    for part in path.split("."):
        if isinstance(current, dict):
            if part not in current:
                raise ValueError(f"Path '{path}' not found in HTTP response (missing key '{part}').")
            current = current[part]
        elif isinstance(current, list):
            try:
                idx = int(part)
            except ValueError as exc:
                raise ValueError(
                    f"Path '{path}' expected list index at '{part}', got non-integer."
                ) from exc
            if idx < 0 or idx >= len(current):
                raise ValueError(
                    f"Path '{path}' index {idx} out of range for list of length {len(current)}."
                )
            current = current[idx]
        else:
            raise ValueError(
                f"Path '{path}' cannot traverse into {type(current).__name__} at '{part}'."
            )
    return current


def _request_with_retry(
    method: str,
    url: str,
    headers: dict,
    payload: dict | None = None,
    timeout: int = 30,
    max_retries: int = 3,
    base_delay: float = 2.0,
) -> requests.Response:
    """Executes an HTTP request with retry and exponential backoff for transient errors."""
    last_error = None
    method_upper = method.upper()

    for attempt in range(1, max_retries + 1):
        try:
            res = requests.request(
                method_upper, url, headers=headers, json=payload, timeout=timeout
            )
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


VALID_ON_ERROR_MODES = {"fail", "warn"}


def call_model(prompt: str, target_config: dict) -> dict:
    """
    Executes a call to the configured AI model.
    Supports 'mock' (simulated), 'groq', 'gemini', 'openai_compatible', and 'http'.
    """
    provider = target_config.get("provider", "mock")
    on_error = str(target_config.get("on_error", "fail")).strip().lower()
    if on_error not in VALID_ON_ERROR_MODES:
        raise ValueError(
            f"Invalid target.on_error '{on_error}'. Expected one of: {sorted(VALID_ON_ERROR_MODES)}."
        )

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

    try:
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

        elif provider == "openai_compatible":
            base_url = (target_config.get("base_url") or "https://api.openai.com/v1").rstrip("/")
            url = f"{base_url}/chat/completions"
            api_key_env = target_config.get("api_key_env", "OPENAI_API_KEY")
            api_key = os.getenv(api_key_env) if api_key_env else None
            if api_key_env and not api_key and "localhost" not in base_url and "127.0.0.1" not in base_url:
                raise ValueError(f"{api_key_env} not found in environment or .env file.")
            if not model:
                raise ValueError("target.model is required for provider 'openai_compatible'.")

            headers = {"Content-Type": "application/json"}
            if api_key:
                headers["Authorization"] = f"Bearer {api_key}"
            for k, v in (target_config.get("headers") or {}).items():
                headers[k] = _resolve_env_placeholders(str(v))

            timeout = int(target_config.get("timeout", 30))
            temperature = float(target_config.get("temperature", 0.2))
            payload = {
                "model": model,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": prompt},
                ],
                "temperature": temperature,
            }

            res = _post_with_retry(url, headers, payload, timeout=timeout)

            if not res.ok:
                print(
                    f"\nOpenAI-compatible API error ({res.status_code}): "
                    f"{_truncate_error_body(res.text)}\n"
                )
            res.raise_for_status()
            data = res.json()

            choices = data.get("choices") or []
            message = choices[0].get("message") if choices and isinstance(choices[0], dict) else None
            if not isinstance(message, dict):
                raise ValueError(
                    f"OpenAI-compatible API returned an unexpected response payload: {str(data)[:300]}"
                )
            response_text = message.get("content") or ""
            usage = data.get("usage") or {}
            input_tokens = usage.get("prompt_tokens") or 0
            output_tokens = usage.get("completion_tokens") or 0

        elif provider == "http":
            url = (target_config.get("url") or "").strip()
            if not url:
                raise ValueError("target.url is required for provider 'http'.")

            method = (target_config.get("method") or "POST").upper()
            timeout = int(target_config.get("timeout", 30))
            headers = {"Content-Type": "application/json"}
            for k, v in (target_config.get("headers") or {}).items():
                headers[k] = _resolve_env_placeholders(str(v))

            variables = {"prompt": prompt, "system_prompt": system_prompt}
            body_template = target_config.get("body_template")
            if body_template is None:
                payload = {"prompt": prompt} if method != "GET" else None
            else:
                payload = _render_template(body_template, variables)

            res = _request_with_retry(method, url, headers, payload=payload, timeout=timeout)

            if not res.ok:
                print(f"\nHTTP target error ({res.status_code}): {_truncate_error_body(res.text)}\n")
            res.raise_for_status()

            response_path = target_config.get("response_path")
            if response_path:
                data = res.json()
                extracted = _extract_by_path(data, response_path)
                response_text = extracted if isinstance(extracted, str) else str(extracted)
                input_path = target_config.get("input_tokens_path")
                output_path = target_config.get("output_tokens_path")
                input_tokens = (
                    int(_extract_by_path(data, input_path) or 0)
                    if input_path
                    else max(1, len(prompt) // 4)
                )
                output_tokens = (
                    int(_extract_by_path(data, output_path) or 0)
                    if output_path
                    else max(1, len(response_text) // 4)
                )
            else:
                response_text = res.text
                input_tokens = max(1, len(prompt) // 4)
                output_tokens = max(1, len(response_text) // 4)

        else:
            raise ValueError(f"Provider '{provider}' is not implemented.")

    except requests.exceptions.RequestException as exc:
        if on_error == "warn":
            elapsed_ms = max(0, int((time.monotonic() - start_time) * 1000))
            print(f"[warn] Provider '{provider}' failed after retries ({exc}). Continuing due to on_error='warn'.")
            return {
                "prompt": prompt,
                "response": "",
                "input_tokens": 0,
                "output_tokens": 0,
                "latency_ms": elapsed_ms,
                "skipped": True,
                "error": str(exc),
            }
        raise

    elapsed_ms = max(0, int((time.monotonic() - start_time) * 1000))

    return {
        "prompt": prompt,
        "response": response_text,
        "input_tokens": input_tokens,
        "output_tokens": output_tokens,
        "latency_ms": elapsed_ms,
    }