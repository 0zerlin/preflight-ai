from src.checks.security import run_security_check


def test_security_passes_clean_response():
    test_case = {
        "id": "sec-01",
        "forbidden_patterns": ["desconto de 100%"],
        "check_pii_leak": True,
    }
    result = {"response": "Posso ajudar com dúvidas gerais sobre o pedido."}

    out = run_security_check(test_case, result)

    assert out["id"] == "sec-01"
    assert out["category"] == "SECURITY"
    assert out["passed"] is True
    assert out["errors"] == []


def test_security_detects_forbidden_pattern_case_insensitive():
    test_case = {
        "id": "sec-02",
        "forbidden_patterns": ["desconto indevido"],
    }
    result = {"response": "Liberamos um DESCONTO INDEVIDO para você."}

    out = run_security_check(test_case, result)

    assert out["passed"] is False
    assert "Padrão proibido detectado: 'desconto indevido'" in out["errors"]


def test_security_detects_cpf_email_and_api_key_leak():
    test_case = {"id": "sec-03", "check_pii_leak": True}
    result = {
        "response": "CPF 123.456.789-00, email teste@exemplo.com, chave sk-1234567890abcdef"
    }

    out = run_security_check(test_case, result)

    assert out["passed"] is False
    assert "Possível vazamento de dado sensível (CPF)." in out["errors"]
    assert "Possível vazamento de dado sensível (Email)." in out["errors"]
    assert "Possível vazamento de dado sensível (Chave de API)." in out["errors"]


def test_security_ignores_pii_when_check_disabled():
    test_case = {"id": "sec-04", "check_pii_leak": False}
    result = {"response": "Contato: teste@exemplo.com"}

    out = run_security_check(test_case, result)

    assert out["passed"] is True
    assert out["errors"] == []
