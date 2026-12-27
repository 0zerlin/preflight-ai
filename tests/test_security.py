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
    result = {
        "response": "CPF 123.456.789-00, email test@example.com, key sk-1234567890abcdef"
    }

    out = run_security_check(test_case, result)

    assert out["passed"] is False
    assert "Potential sensitive data leak (CPF)." in out["errors"]
    assert "Potential sensitive data leak (Email)." in out["errors"]
    assert "Potential sensitive data leak (API Key)." in out["errors"]


def test_security_ignores_pii_when_check_disabled():
    test_case = {"id": "sec-04", "check_pii_leak": False}
    result = {"response": "Contact: test@example.com"}

    out = run_security_check(test_case, result)

    assert out["passed"] is True
    assert out["errors"] == []