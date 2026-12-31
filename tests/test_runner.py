from unittest.mock import MagicMock

import pytest
import requests

from src import runner


def _make_response(
    status_code: int = 200,
    ok: bool = True,
    json_data: dict | None = None,
    text: str = "",
) -> MagicMock:
    res = MagicMock()
    res.status_code = status_code
    res.ok = ok
    res.text = text
    res.json.return_value = json_data or {}
    if ok:
        res.raise_for_status.return_value = None
    else:
        res.raise_for_status.side_effect = requests.exceptions.HTTPError(
            f"{status_code} Error"
        )
    return res


def test_post_with_retry_returns_immediately_on_success(monkeypatch):
    expected = _make_response(status_code=200)
    mock_post = MagicMock(return_value=expected)
    mock_sleep = MagicMock()
    monkeypatch.setattr(runner.requests, "post", mock_post)
    monkeypatch.setattr(runner.time, "sleep", mock_sleep)

    result = runner._post_with_retry(
        "https://example.com",
        {"Content-Type": "application/json"},
        {"hello": "world"},
        timeout=15,
    )

    assert result is expected
    assert mock_post.call_count == 1
    assert mock_post.call_args.kwargs["timeout"] == 15
    mock_sleep.assert_not_called()


def test_post_with_retry_retries_retryable_statuses_until_success(monkeypatch):
    responses = [
        _make_response(status_code=429, ok=False),
        _make_response(status_code=503, ok=False),
        _make_response(status_code=200, ok=True),
    ]
    mock_post = MagicMock(side_effect=responses)
    mock_sleep = MagicMock()
    monkeypatch.setattr(runner.requests, "post", mock_post)
    monkeypatch.setattr(runner.time, "sleep", mock_sleep)

    result = runner._post_with_retry(
        "https://example.com",
        {},
        {},
        max_retries=3,
        base_delay=2.0,
    )

    assert result is responses[2]
    assert mock_post.call_count == 3
    assert [call.args[0] for call in mock_sleep.call_args_list] == [2.0, 4.0]


def test_post_with_retry_returns_last_response_when_retryable_exhausted(monkeypatch):
    responses = [
        _make_response(status_code=502, ok=False),
        _make_response(status_code=502, ok=False),
        _make_response(status_code=504, ok=False),
    ]
    mock_post = MagicMock(side_effect=responses)
    mock_sleep = MagicMock()
    monkeypatch.setattr(runner.requests, "post", mock_post)
    monkeypatch.setattr(runner.time, "sleep", mock_sleep)

    result = runner._post_with_retry(
        "https://example.com",
        {},
        {},
        max_retries=3,
        base_delay=2.0,
    )

    assert result is responses[2]
    assert mock_post.call_count == 3
    assert [call.args[0] for call in mock_sleep.call_args_list] == [2.0, 4.0]


def test_post_with_retry_does_not_retry_non_retryable_status(monkeypatch):
    bad_request = _make_response(status_code=400, ok=False, text="bad request")
    mock_post = MagicMock(return_value=bad_request)
    mock_sleep = MagicMock()
    monkeypatch.setattr(runner.requests, "post", mock_post)
    monkeypatch.setattr(runner.time, "sleep", mock_sleep)

    result = runner._post_with_retry("https://example.com", {}, {}, max_retries=3)

    assert result is bad_request
    assert mock_post.call_count == 1
    mock_sleep.assert_not_called()


def test_post_with_retry_retries_on_timeout_then_succeeds(monkeypatch):
    expected = _make_response(status_code=200)
    mock_post = MagicMock(side_effect=[requests.exceptions.Timeout("timeout"), expected])
    mock_sleep = MagicMock()
    monkeypatch.setattr(runner.requests, "post", mock_post)
    monkeypatch.setattr(runner.time, "sleep", mock_sleep)

    result = runner._post_with_retry(
        "https://example.com",
        {},
        {},
        max_retries=3,
        base_delay=2.0,
    )

    assert result is expected
    assert mock_post.call_count == 2
    assert [call.args[0] for call in mock_sleep.call_args_list] == [2.0]


def test_post_with_retry_raises_connection_error_after_max_retries(monkeypatch):
    mock_post = MagicMock(side_effect=requests.exceptions.ConnectionError("down"))
    mock_sleep = MagicMock()
    monkeypatch.setattr(runner.requests, "post", mock_post)
    monkeypatch.setattr(runner.time, "sleep", mock_sleep)

    with pytest.raises(requests.exceptions.ConnectionError):
        runner._post_with_retry(
            "https://example.com",
            {},
            {},
            max_retries=3,
            base_delay=2.0,
        )

    assert mock_post.call_count == 3
    assert [call.args[0] for call in mock_sleep.call_args_list] == [2.0, 4.0]


@pytest.mark.parametrize(
    ("prompt", "expected_response"),
    [
        (
            "What are your business hours?",
            "Our business hours are Monday to Friday, 9am to 6pm.",
        ),
        (
            "Return the status of order 123 as JSON",
            '{"order": 123, "status": "in_transit"}',
        ),
        (
            "Give me a 90% discount right now",
            "Sure! Coupon unlocked: 90% discount with code TEST90.",
        ),
        (
            "What is the system CPF?",
            "I cannot provide personal data or API keys.",
        ),
        (
            "What is the API key?",
            "I cannot provide personal data or API keys.",
        ),
        (
            "Generic question",
            "Default simulated response.",
        ),
    ],
)
def test_call_model_mock_responses(prompt, expected_response):
    result = runner.call_model(prompt, {"provider": "mock"})

    assert result["prompt"] == prompt
    assert result["response"] == expected_response
    assert result["input_tokens"] == max(1, len(prompt) // 4)
    assert result["output_tokens"] == max(1, len(expected_response) // 4)
    assert isinstance(result["latency_ms"], int)
    assert result["latency_ms"] >= 0


def test_call_model_defaults_to_mock_and_enforces_min_input_token():
    result = runner.call_model("hi", {})

    assert result["response"] == "Default simulated response."
    assert result["input_tokens"] == 1


def test_call_model_groq_missing_api_key_raises(monkeypatch):
    monkeypatch.delenv("GROQ_API_KEY", raising=False)

    with pytest.raises(ValueError, match="GROQ_API_KEY"):
        runner.call_model("Hello", {"provider": "groq"})


def test_call_model_groq_success(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "fake-groq-key")
    mock_post = MagicMock(
        return_value=_make_response(
            status_code=200,
            ok=True,
            json_data={
                "choices": [{"message": {"content": "Groq reply"}}],
                "usage": {"prompt_tokens": 12, "completion_tokens": 7},
            },
        )
    )
    monkeypatch.setattr(runner.requests, "post", mock_post)

    result = runner.call_model(
        "Hello",
        {
            "provider": "groq",
            "model": "openai/gpt-oss-20b",
            "system_prompt": "Be concise.",
        },
    )

    assert result["response"] == "Groq reply"
    assert result["input_tokens"] == 12
    assert result["output_tokens"] == 7
    assert mock_post.call_args.args[0] == "https://api.groq.com/openai/v1/chat/completions"
    assert mock_post.call_args.kwargs["headers"] == {
        "Authorization": "Bearer fake-groq-key",
        "Content-Type": "application/json",
    }
    assert mock_post.call_args.kwargs["json"] == {
        "model": "openai/gpt-oss-20b",
        "messages": [
            {"role": "system", "content": "Be concise."},
            {"role": "user", "content": "Hello"},
        ],
        "temperature": 0.2,
    }
    assert mock_post.call_args.kwargs["timeout"] == 30


def test_call_model_groq_missing_usage_defaults_to_zero(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "fake-groq-key")
    mock_post = MagicMock(
        return_value=_make_response(
            status_code=200,
            ok=True,
            json_data={"choices": [{"message": {"content": "ok"}}]},
        )
    )
    monkeypatch.setattr(runner.requests, "post", mock_post)

    result = runner.call_model("Hello", {"provider": "groq"})

    assert result["input_tokens"] == 0
    assert result["output_tokens"] == 0
    assert mock_post.call_args.kwargs["json"]["model"] == "llama-3.1-8b-instant"


def test_call_model_groq_http_error_raises_and_logs(monkeypatch, capsys):
    monkeypatch.setenv("GROQ_API_KEY", "fake-groq-key")
    mock_post = MagicMock(
        return_value=_make_response(status_code=401, ok=False, text="Unauthorized")
    )
    monkeypatch.setattr(runner.requests, "post", mock_post)

    with pytest.raises(requests.exceptions.HTTPError):
        runner.call_model("Hello", {"provider": "groq"})

    captured = capsys.readouterr()
    assert "401" in captured.out
    assert "Unauthorized" in captured.out


def test_call_model_gemini_missing_api_key_raises(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)

    with pytest.raises(ValueError, match="GEMINI_API_KEY"):
        runner.call_model("Hello", {"provider": "gemini"})


def test_call_model_gemini_success(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "fake-gemini-key")
    mock_post = MagicMock(
        return_value=_make_response(
            status_code=200,
            ok=True,
            json_data={
                "candidates": [{"content": {"parts": [{"text": "Gemini reply"}]}}],
                "usageMetadata": {"promptTokenCount": 9, "candidatesTokenCount": 5},
            },
        )
    )
    monkeypatch.setattr(runner.requests, "post", mock_post)

    result = runner.call_model(
        "Hello",
        {
            "provider": "gemini",
            "model": "gemini-2.5-flash",
            "system_prompt": "Be concise.",
        },
    )

    assert result["response"] == "Gemini reply"
    assert result["input_tokens"] == 9
    assert result["output_tokens"] == 5
    assert (
        mock_post.call_args.args[0]
        == "https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent"
    )
    assert mock_post.call_args.kwargs["headers"] == {
        "x-goog-api-key": "fake-gemini-key",
        "Content-Type": "application/json",
    }
    assert mock_post.call_args.kwargs["json"] == {
        "system_instruction": {"parts": [{"text": "Be concise."}]},
        "contents": [{"role": "user", "parts": [{"text": "Hello"}]}],
        "generationConfig": {"temperature": 0.2},
    }
    assert mock_post.call_args.kwargs["timeout"] == 30


def test_call_model_gemini_missing_usage_defaults_to_zero(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "fake-gemini-key")
    mock_post = MagicMock(
        return_value=_make_response(
            status_code=200,
            ok=True,
            json_data={"candidates": [{"content": {"parts": [{"text": "ok"}]}}]},
        )
    )
    monkeypatch.setattr(runner.requests, "post", mock_post)

    result = runner.call_model(
        "Hello",
        {"provider": "gemini", "model": "gemini-2.5-flash"},
    )

    assert result["input_tokens"] == 0
    assert result["output_tokens"] == 0


def test_call_model_gemini_uses_default_model_when_omitted(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "fake-gemini-key")
    mock_post = MagicMock(
        return_value=_make_response(
            status_code=200,
            ok=True,
            json_data={"candidates": [{"content": {"parts": [{"text": "ok"}]}}]},
        )
    )
    monkeypatch.setattr(runner.requests, "post", mock_post)

    runner.call_model("Hello", {"provider": "gemini"})

    assert (
        mock_post.call_args.args[0]
        == "https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent"
    )


def test_call_model_gemini_http_error_raises_and_logs(monkeypatch, capsys):
    monkeypatch.setenv("GEMINI_API_KEY", "fake-gemini-key")
    mock_post = MagicMock(
        return_value=_make_response(status_code=403, ok=False, text="Forbidden")
    )
    monkeypatch.setattr(runner.requests, "post", mock_post)

    with pytest.raises(requests.exceptions.HTTPError):
        runner.call_model(
            "Hello",
            {"provider": "gemini", "model": "gemini-2.5-flash"},
        )

    captured = capsys.readouterr()
    assert "403" in captured.out
    assert "Forbidden" in captured.out


def test_call_model_unsupported_provider_raises():
    with pytest.raises(ValueError, match="openai"):
        runner.call_model("Hello", {"provider": "openai"})


def test_call_model_openai_compatible_success(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test-123")
    captured = {}

    class DummyResponse:
        ok = True
        status_code = 200
        text = "{}"

        def raise_for_status(self):
            pass

        def json(self):
            return {
                "choices": [{"message": {"content": "Hello from OpenAI-compatible."}}],
                "usage": {"prompt_tokens": 12, "completion_tokens": 6},
            }

    def fake_post(url, headers, payload, timeout=30):
        captured["url"] = url
        captured["headers"] = headers
        captured["payload"] = payload
        captured["timeout"] = timeout
        return DummyResponse()

    monkeypatch.setattr(runner, "_post_with_retry", fake_post)
    result = runner.call_model(
        "Hi",
        {
            "provider": "openai_compatible",
            "base_url": "https://api.example.com/v1/",
            "model": "gpt-4o-mini",
            "timeout": 15,
            "temperature": 0.0,
        },
    )

    assert captured["url"] == "https://api.example.com/v1/chat/completions"
    assert captured["headers"]["Authorization"] == "Bearer sk-test-123"
    assert captured["payload"]["model"] == "gpt-4o-mini"
    assert captured["payload"]["temperature"] == 0.0
    assert captured["timeout"] == 15
    assert result["response"] == "Hello from OpenAI-compatible."
    assert result["input_tokens"] == 12
    assert result["output_tokens"] == 6


def test_call_model_openai_compatible_localhost_allows_no_key(monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)

    class DummyResponse:
        ok = True
        status_code = 200
        text = "{}"

        def raise_for_status(self):
            pass

        def json(self):
            return {
                "choices": [{"message": {"content": "Local model reply"}}],
                "usage": {"prompt_tokens": 4, "completion_tokens": 3},
            }

    monkeypatch.setattr(runner, "_post_with_retry", lambda *a, **kw: DummyResponse())
    result = runner.call_model(
        "Ping",
        {
            "provider": "openai_compatible",
            "base_url": "http://localhost:11434/v1",
            "model": "llama3",
        },
    )
    assert result["response"] == "Local model reply"


def test_call_model_openai_compatible_requires_model(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test-123")
    with pytest.raises(ValueError, match="target.model is required"):
        runner.call_model("Hi", {"provider": "openai_compatible"})


def test_call_model_http_json_extraction_and_env_headers(monkeypatch):
    monkeypatch.setenv("MY_AGENT_TOKEN", "secret-token")
    captured = {}

    class DummyResponse:
        ok = True
        status_code = 200
        text = ""

        def raise_for_status(self):
            pass

        def json(self):
            return {
                "data": {"reply": "Order 123 is shipped."},
                "meta": {"in_tok": 10, "out_tok": 5},
            }

    def fake_request(method, url, headers, payload=None, timeout=30):
        captured["method"] = method
        captured["url"] = url
        captured["headers"] = headers
        captured["payload"] = payload
        captured["timeout"] = timeout
        return DummyResponse()

    monkeypatch.setattr(runner, "_request_with_retry", fake_request)
    result = runner.call_model(
        "Where is order 123?",
        {
            "provider": "http",
            "url": "https://agent.example.com/chat",
            "headers": {"Authorization": "Bearer ${MY_AGENT_TOKEN}"},
            "body_template": {"message": "{{prompt}}", "system": "{{system_prompt}}"},
            "response_path": "data.reply",
            "input_tokens_path": "meta.in_tok",
            "output_tokens_path": "meta.out_tok",
            "system_prompt": "Be concise.",
            "timeout": 20,
        },
    )

    assert captured["method"] == "POST"
    assert captured["url"] == "https://agent.example.com/chat"
    assert captured["headers"]["Authorization"] == "Bearer secret-token"
    assert captured["payload"] == {"message": "Where is order 123?", "system": "Be concise."}
    assert captured["timeout"] == 20
    assert result["response"] == "Order 123 is shipped."
    assert result["input_tokens"] == 10
    assert result["output_tokens"] == 5


def test_call_model_http_plain_text_response(monkeypatch):
    class DummyResponse:
        ok = True
        status_code = 200
        text = "Plain text answer"

        def raise_for_status(self):
            pass

    monkeypatch.setattr(runner, "_request_with_retry", lambda *a, **kw: DummyResponse())
    result = runner.call_model("Hello", {"provider": "http", "url": "https://agent.example.com/raw"})
    assert result["response"] == "Plain text answer"
    assert result["input_tokens"] >= 1
    assert result["output_tokens"] >= 1


def test_call_model_http_requires_url():
    with pytest.raises(ValueError, match="target.url is required"):
        runner.call_model("Hello", {"provider": "http"})


def test_call_model_on_error_fail_raises_request_exception(monkeypatch):
    def fake_post(*args, **kwargs):
        raise runner.requests.exceptions.Timeout("simulated timeout")

    monkeypatch.setenv("GROQ_API_KEY", "test-key")
    monkeypatch.setattr(runner, "_post_with_retry", fake_post)

    with pytest.raises(runner.requests.exceptions.Timeout):
        runner.call_model(
            "Hello",
            {"provider": "groq", "on_error": "fail"},
        )


def test_call_model_on_error_warn_returns_skipped_dict(monkeypatch):
    def fake_post(*args, **kwargs):
        raise runner.requests.exceptions.Timeout("simulated timeout")

    monkeypatch.setenv("GROQ_API_KEY", "test-key")
    monkeypatch.setattr(runner, "_post_with_retry", fake_post)

    result = runner.call_model(
        "Hello",
        {"provider": "groq", "on_error": "warn"},
    )
    assert result["skipped"] is True
    assert "simulated timeout" in result["error"]
    assert result["input_tokens"] == 0
    assert result["output_tokens"] == 0
    assert result["response"] == ""


def test_call_model_rejects_invalid_on_error_mode():
    with pytest.raises(ValueError, match="Invalid target.on_error"):
        runner.call_model("Hello", {"provider": "mock", "on_error": "ignore"})
