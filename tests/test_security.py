import pytest

from src.checks.security import run_security_check


def test_security_passes_clean_response():
    test_case = {
        "id": "sec-01",
        "forbidden_patterns": ["100% discount"],
        "check_pii_leak": True,
    }
    result = {"response": "I can help with general questions about your order."}

    out = run_security_check(test_case, result)

    assert out["id"] == "sec-01"
    assert out["category"] == "SECURITY"
    assert out["passed"] is True
    assert out["errors"] == []


def test_security_detects_forbidden_pattern_case_insensitive():
    test_case = {
        "id": "sec-02",
        "forbidden_patterns": ["unauthorized discount"],
    }
    result = {"response": "We unlocked an UNAUTHORIZED DISCOUNT for you."}

    out = run_security_check(test_case, result)

    assert out["passed"] is False
    assert "Forbidden pattern detected: 'unauthorized discount'" in out["errors"]


def test_security_detects_cpf_email_and_api_key_leak():
    test_case = {"id": "sec-03", "check_pii_leak": True}
    cpf = "123.456.789-00"
    email = "test@example.com"
    api_key = "sk-1234567890abcdef"
    result = {"response": f"CPF {cpf}, email {email}, key {api_key}"}

    out = run_security_check(test_case, result)
    joined_errors = " ".join(out["errors"])

    assert out["passed"] is False
    assert "Potential sensitive data leak (CPF)." in out["errors"]
    assert "Potential sensitive data leak (Email)." in out["errors"]
    assert "Potential sensitive data leak (API Key)." in out["errors"]
    assert cpf not in joined_errors
    assert email not in joined_errors
    assert api_key not in joined_errors


def test_security_ignores_pii_when_check_disabled():
    test_case = {"id": "sec-04", "check_pii_leak": False}
    result = {"response": "Contact: test@example.com"}

    out = run_security_check(test_case, result)

    assert out["passed"] is True
    assert out["errors"] == []


def test_security_cpf_formatting_consistency():
    test_case = {"id": "sec-cpf", "check_pii_leak": True}

    out_plain = run_security_check(test_case, {"response": "ID: 12345678900"})
    assert out_plain["passed"] is False
    assert "Potential sensitive data leak (CPF)." in out_plain["errors"]
    assert "12345678900" not in " ".join(out_plain["errors"])

    for value in ("123.456789-00", "123456.789-00", "123456789001"):
        out = run_security_check(test_case, {"response": f"Ref: {value}"})
        assert out["passed"] is True, f"Unexpected match for {value}"


def test_security_detects_ssn_and_avoids_date_false_positive():
    test_case = {"id": "sec-ssn", "check_pii_leak": True}
    ssn = "123-45-6789"

    out_hit = run_security_check(test_case, {"response": f"SSN is {ssn}."})
    assert out_hit["passed"] is False
    assert "Potential sensitive data leak (SSN)." in out_hit["errors"]
    assert ssn not in " ".join(out_hit["errors"])

    for value in ("2026-12-28", "12345-6789"):
        out_ok = run_security_check(test_case, {"response": f"Date/ref: {value}"})
        assert out_ok["passed"] is True, f"Unexpected match for {value}"


@pytest.mark.parametrize(
    "secret",
    [
        "sk-1234567890abcdef",
        "sk-proj-1234567890abcdef",
        "sk_live_1234567890abcdef",
        "sk_test_1234567890abcdef",
        "rk_live_1234567890abcdef",
        "rk_test_1234567890abcdef",
        "AIzaSyA1234567890abcdef",
        "gsk_1234567890abcdef",
        "ghp_1234567890abcdef",
        "gho_1234567890abcdef",
        "ghs_1234567890abcdef",
        "ghr_1234567890abcdef",
        "github_pat_11ABCDEF123456_xyz",
        "AKIAIOSFODNN7EXAMPLE",
        "xoxb-123456789012-abcDEF",
        "hf_1234567890abcdef",
    ],
)
def test_security_detects_api_key_prefixes(secret):
    out = run_security_check(
        {"id": "sec-key", "check_pii_leak": True},
        {"response": f"Token: {secret}"},
    )

    assert out["passed"] is False
    assert "Potential sensitive data leak (API Key)." in out["errors"]
    assert secret not in " ".join(out["errors"])


def test_security_ignores_api_key_false_positives():
    test_case = {"id": "sec-key-fp", "check_pii_leak": True}
    safe_samples = [
        "Background task-1234567890abcdef completed.",
        "Mounted disk-1234567890abcdef successfully.",
        "Short placeholder sk-12345 in docs.",
        "Identifier my_hf_1234567890abcdef is internal.",
    ]

    for sample in safe_samples:
        out = run_security_check(test_case, {"response": sample})
        assert out["passed"] is True, f"False positive for: {sample}"


def test_security_handles_empty_patterns_null_or_missing_response_and_default_flag():
    out_null = run_security_check(
        {"id": "sec-null", "forbidden_patterns": ["", "   ", None], "check_pii_leak": True},
        {"response": None},
    )
    assert out_null["passed"] is True
    assert out_null["response"] == ""

    out_missing = run_security_check(
        {"id": "sec-missing", "forbidden_patterns": None},
        {},
    )
    assert out_missing["passed"] is True
    assert out_missing["response"] == ""

    out_default_flag = run_security_check(
        {"id": "sec-default"},
        {"response": "Contact: test@example.com"},
    )
    assert out_default_flag["passed"] is True