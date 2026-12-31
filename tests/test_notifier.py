from unittest.mock import MagicMock

from src.notifier import build_notification_payload, send_webhook_notification


def test_build_payload_slack_and_discord():
    slack_payload = build_notification_payload(
        "https://hooks.slack.com/services/T000/B000/XXX",
        {"name": "demo", "version": "1.1.0"},
        "FAIL",
        [{"id": "cpf_check", "passed": False}],
        cost={"estimated_cost_usd": 0.01, "max_cost_usd": 0.05},
        latency={"max_observed_ms": 400, "max_latency_ms": 5000},
    )
    assert "text" in slack_payload
    assert "cpf_check" in slack_payload["text"]

    discord_payload = build_notification_payload(
        "https://discord.com/api/webhooks/123/abc",
        {"name": "demo", "version": "1.1.0"},
        "FAIL",
        [{"id": "cpf_check", "passed": False}],
    )
    assert "content" in discord_payload
    assert "PreflightAI [FAIL]" in discord_payload["content"]


def test_send_webhook_skips_pass_when_notify_on_fail():
    sent = send_webhook_notification(
        {"webhook_url": "https://hooks.slack.com/services/X", "notify_on": "fail"},
        {"name": "demo"},
        "PASS",
        [],
    )
    assert sent is False


def test_send_webhook_posts_on_fail(monkeypatch):
    mock_resp = MagicMock()
    mock_resp.status = 200
    mock_resp.__enter__.return_value = mock_resp

    def fake_urlopen(req, timeout=10):
        return mock_resp

    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)
    sent = send_webhook_notification(
        {"webhook_url": "https://discord.com/api/webhooks/123/abc"},
        {"name": "demo", "version": "1.1.0"},
        "FAIL",
        [{"id": "leak", "passed": False}],
    )
    assert sent is True
