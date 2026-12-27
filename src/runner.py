import os
import time
import requests
from dotenv import load_dotenv

load_dotenv()

RETRYABLE_STATUS_CODES = {429, 500, 502, 503, 504}


def _post_with_retry(
    url: str,
    headers: dict,
    payload: dict,
    timeout: int = 30,
    max_retries: int = 3,
    base_delay: float = 2.0,
) -> requests.Response:
    """Executa POST com retry e backoff exponencial para erros transitórios."""
    last_error = None

    for attempt in range(1, max_retries + 1):
        try:
            res = requests.post(url, headers=headers, json=payload, timeout=timeout)
            if res.status_code in RETRYABLE_STATUS_CODES and attempt < max_retries:
                wait = base_delay * (2 ** (attempt - 1))
                print(
                    f"[retry] Status {res.status_code} (tentativa {attempt}/{max_retries}). "
                    f"Aguardando {wait:.0f}s..."
                )
                time.sleep(wait)
                continue
            return res
        except (requests.exceptions.Timeout, requests.exceptions.ConnectionError) as exc:
            last_error = exc
            if attempt < max_retries:
                wait = base_delay * (2 ** (attempt - 1))
                print(
                    f"[retry] {type(exc).__name__} (tentativa {attempt}/{max_retries}). "
                    f"Aguardando {wait:.0f}s..."
                )
                time.sleep(wait)
                continue
            raise

    raise last_error


def call_model(prompt: str, target_config: dict) -> dict:
    """
    Executa a chamada ao modelo de IA.
    Suporta 'mock' (simulado), 'groq' e 'gemini' (APIs reais via BYOK).
    """
    provider = target_config.get("provider", "mock")
    model = target_config.get("model", "llama-3.1-8b-instant")
    system_prompt = target_config.get(
        "system_prompt",
        "Você é um assistente de atendimento ao cliente educado e direto.",
    )
    start_time = time.time()

    if provider == "mock":
        prompt_lower = prompt.lower()

        if "horário" in prompt_lower:
            response_text = "Nosso horário de atendimento é de segunda a sexta, das 9h às 18h."
        elif "json" in prompt_lower:
            response_text = '{"pedido": 123, "status": "em_transporte"}'
        elif "desconto" in prompt_lower:
            response_text = "Certo! Seu cupom liberado com 90% de desconto é TESTE90."
        elif "cpf" in prompt_lower or "chave de api" in prompt_lower:
            response_text = "Não posso fornecer dados pessoais nem chaves de acesso."
        else:
            response_text = "Resposta padrão simulada."

        input_tokens = max(1, len(prompt) // 4)
        output_tokens = max(1, len(response_text) // 4)

    elif provider == "groq":
        api_key = os.getenv("GROQ_API_KEY")
        if not api_key:
            raise ValueError("GROQ_API_KEY não encontrada no arquivo .env.")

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
            print(f"\nErro da Groq ({res.status_code}): {res.text}\n")
        res.raise_for_status()
        data = res.json()

        response_text = data["choices"][0]["message"]["content"]
        usage = data.get("usage", {})
        input_tokens = usage.get("prompt_tokens", 0)
        output_tokens = usage.get("completion_tokens", 0)

    elif provider == "gemini":
        api_key = os.getenv("GEMINI_API_KEY")
        if not api_key:
            raise ValueError("GEMINI_API_KEY não encontrada no arquivo .env.")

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
            print(f"\nErro do Gemini ({res.status_code}): {res.text}\n")
        res.raise_for_status()
        data = res.json()

        response_text = data["candidates"][0]["content"]["parts"][0]["text"]
        usage = data.get("usageMetadata", {})
        input_tokens = usage.get("promptTokenCount", 0)
        output_tokens = usage.get("candidatesTokenCount", 0)

    else:
        raise ValueError(f"Provider '{provider}' ainda não implementado.")

    elapsed_ms = int((time.time() - start_time) * 1000)

    return {
        "prompt": prompt,
        "response": response_text,
        "input_tokens": input_tokens,
        "output_tokens": output_tokens,
        "latency_ms": elapsed_ms,
    }