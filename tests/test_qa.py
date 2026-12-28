from src.checks.qa import run_qa_check


def test_qa_passes_with_required_words_and_valid_json():
    test_case = {
        "id": "qa-01",
        "must_contain": ["ok", "status"],
        "must_not_contain": ["error"],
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
        "must_contain": ["approved"],
        "must_not_contain": ["forbidden"],
    }
    result = {"response": "This text contains a forbidden term."}

    out = run_qa_check(test_case, result)

    assert out["passed"] is False
    assert "Missing required word: 'approved'" in out["errors"]
    assert "Found forbidden word: 'forbidden'" in out["errors"]
    assert "Response snippet: This text contains a forbidden term." in out["errors"]


def test_qa_fails_on_invalid_json():
    test_case = {"id": "qa-03", "expect_json": True}
    result = {"response": "this is not json"}

    out = run_qa_check(test_case, result)

    assert out["passed"] is False
    assert "Response is not valid JSON." in out["errors"]
    assert "Response snippet: this is not json" in out["errors"]


def test_qa_accepts_plain_json_without_markdown():
    test_case = {"id": "qa-04", "expect_json": True}
    result = {"response": '{"ok": true}'}

    out = run_qa_check(test_case, result)

    assert out["passed"] is True
    assert out["errors"] == []


def test_qa_failure_snippet_truncates_and_normalizes_whitespace():
    test_case = {"id": "qa-05", "must_contain": ["expected"]}
    result = {"response": "alpha beta\n" * 30}

    out = run_qa_check(test_case, result)

    assert out["passed"] is False
    snippet_entry = next(e for e in out["errors"] if e.startswith("Response snippet: "))
    snippet = snippet_entry.removeprefix("Response snippet: ")
    assert "\n" not in snippet
    assert snippet.endswith("...")
    assert len(snippet) <= 160


def test_qa_failure_snippet_handles_empty_response():
    test_case = {"id": "qa-06", "must_contain": ["expected"]}
    result = {"response": "   \n\t  "}

    out = run_qa_check(test_case, result)

    assert out["passed"] is False
    assert "Response snippet: <empty>" in out["errors"]