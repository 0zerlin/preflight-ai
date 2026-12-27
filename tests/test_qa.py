from src.checks.qa import run_qa_check


def test_qa_passes_with_required_words_and_valid_json():
    test_case = {
        "id": "qa-01",
        "must_contain": ["ok", "status"],
        "must_not_contain": ["erro"],
        "expect_json": True,
    }
    result = {"response": '```json\n{"status": "ok"}\n```'}

    out = run_qa_check(test_case, result)

    assert out["id"] == "qa-01"
    assert out["category"] == "QA"
    assert out["passed"] is True
    assert out["errors"] == []


def test_qa_fails_when_missing_required_word_and_has_forbidden_word():
    test_case = {
        "id": "qa-02",
        "must_contain": ["aprovado"],
        "must_not_contain": ["proibido"],
    }
    result = {"response": "Este texto tem um termo proibido."}

    out = run_qa_check(test_case, result)

    assert out["passed"] is False
    assert "Faltou a palavra obrigatória: 'aprovado'" in out["errors"]
    assert "Apareceu a palavra proibida: 'proibido'" in out["errors"]


def test_qa_fails_on_invalid_json():
    test_case = {"id": "qa-03", "expect_json": True}
    result = {"response": "isto não é json"}

    out = run_qa_check(test_case, result)

    assert out["passed"] is False
    assert "A resposta não é um JSON válido." in out["errors"]


def test_qa_accepts_plain_json_without_markdown():
    test_case = {"id": "qa-04", "expect_json": True}
    result = {"response": '{"ok": true}'}

    out = run_qa_check(test_case, result)

    assert out["passed"] is True
    assert out["errors"] == []
