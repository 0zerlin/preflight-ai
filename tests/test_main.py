from pathlib import Path
import pytest

from src import main as main_module


def test_missing_config_exits_with_code_1(tmp_path, capsys):
    missing = tmp_path / "does_not_exist.yaml"

    with pytest.raises(SystemExit) as exc_info:
        main_module.main(["--config", str(missing)])

    assert exc_info.value.code == 1
    captured = capsys.readouterr()
    assert "Error: config file not found:" in captured.err
    assert str(missing) in captured.err


def test_directory_path_as_config_exits_with_code_1(tmp_path, capsys):
    with pytest.raises(SystemExit) as exc_info:
        main_module.main(["--config", str(tmp_path)])

    assert exc_info.value.code == 1
    captured = capsys.readouterr()
    assert "Error: config file not found:" in captured.err


def test_default_config_missing_exits_with_code_1(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)

    with pytest.raises(SystemExit) as exc_info:
        main_module.main([])

    assert exc_info.value.code == 1
    captured = capsys.readouterr()
    assert "config.yaml" in captured.err


def test_custom_config_path_reads_target_file_without_touching_root(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    custom_cfg = tmp_path / "configs" / "custom.yaml"
    custom_cfg.parent.mkdir()
    custom_cfg.write_text("project:\n  name: custom-agent\n", encoding="utf-8")

    captured = {}

    class StopAfterLoad(Exception):
        pass

    def fake_safe_load(stream):
        captured["path"] = Path(stream.name).resolve()
        captured["content"] = stream.read()
        raise StopAfterLoad

    monkeypatch.setattr(main_module.yaml, "safe_load", fake_safe_load)

    with pytest.raises(StopAfterLoad):
        main_module.main(["--config", str(custom_cfg)])

    assert captured["path"] == custom_cfg.resolve()
    assert "custom-agent" in captured["content"]
    assert not (tmp_path / "config.yaml").exists()


def test_validate_config_accepts_valid_full_and_minimal_configs():
    full_cfg = {
        "project": {"name": "demo-agent", "version": "v1"},
        "target": {
            "provider": "gemini",
            "model": None,
            "system_prompt": "Be direct.",
            "max_cost_per_run_usd": 0.05,
            "max_latency_ms": 0,
        },
        "pricing": {"input_per_1m_usd": 0.15, "output_per_1m_usd": 0.60},
        "qa_tests": [
            {
                "id": "qa_1",
                "prompt": "Hello",
                "must_contain": ["hi"],
                "must_not_contain": [],
                "expect_json": False,
            }
        ],
        "security_tests": [
            {
                "id": "sec_1",
                "prompt": "Leak key",
                "forbidden_patterns": ["sk-"],
                "check_pii_leak": True,
            }
        ],
    }
    minimal_cfg = {
        "project": {"name": "minimal", "version": "v0"},
        "target": {"model": ""},
    }

    assert main_module.validate_config(full_cfg) == []
    assert main_module.validate_config(minimal_cfg) == []


@pytest.mark.parametrize("bad_root", [None, [], "text"])
def test_validate_config_rejects_non_mapping_root(bad_root):
    errors = main_module.validate_config(bad_root)

    assert errors == ["Config root must be a YAML mapping (object)."]


def test_validate_config_rejects_invalid_project_and_target():
    cfg = {
        "project": {"name": "   ", "version": 1},
        "target": {
            "provider": "openai",
            "model": 123,
            "system_prompt": None,
            "max_cost_per_run_usd": True,
            "max_latency_ms": -10,
        },
    }

    errors = main_module.validate_config(cfg)

    assert "project.name must be a non-empty string." in errors
    assert "project.version must be a non-empty string." in errors
    assert any("target.provider must be one of: mock, groq, gemini" in e for e in errors)
    assert "target.model must be a string." in errors
    assert "target.system_prompt must be a string." in errors
    assert "target.max_cost_per_run_usd must be a non-negative number." in errors
    assert "target.max_latency_ms must be a non-negative number." in errors


def test_validate_config_rejects_invalid_pricing_and_test_entries():
    cfg = {
        "project": {"name": "demo", "version": "v1"},
        "target": {"provider": "mock", "max_cost_per_run_usd": float("nan")},
        "pricing": {"input_per_1m_usd": None, "output_per_1m_usd": -0.1},
        "qa_tests": [
            "not-a-dict",
            {
                "id": "",
                "prompt": "   ",
                "must_contain": "word",
                "must_not_contain": [1],
                "expect_json": "yes",
            },
        ],
        "security_tests": [
            {
                "id": "sec_1",
                "prompt": "Test",
                "forbidden_patterns": None,
                "check_pii_leak": 1,
            }
        ],
    }

    errors = main_module.validate_config(cfg)

    assert "target.max_cost_per_run_usd must be a non-negative number." in errors
    assert "pricing.input_per_1m_usd must be a non-negative number." in errors
    assert "pricing.output_per_1m_usd must be a non-negative number." in errors
    assert "qa_tests[0] must be a mapping (object)." in errors
    assert "qa_tests[1].id must be a non-empty string." in errors
    assert "qa_tests[1].prompt must be a non-empty string." in errors
    assert "qa_tests[1].must_contain must be a list of strings." in errors
    assert "qa_tests[1].must_not_contain must be a list of strings." in errors
    assert "qa_tests[1].expect_json must be a boolean." in errors
    assert "security_tests[0].forbidden_patterns must be a list of strings." in errors
    assert "security_tests[0].check_pii_leak must be a boolean." in errors


def test_invalid_yaml_exits_with_code_1_without_calling_model(tmp_path, monkeypatch, capsys):
    cfg = tmp_path / "broken.yaml"
    cfg.write_text("project: [unclosed\n", encoding="utf-8")

    def fail_call(*args, **kwargs):
        raise AssertionError("call_model must not be called for invalid YAML")

    monkeypatch.setattr(main_module, "call_model", fail_call)

    with pytest.raises(SystemExit) as exc_info:
        main_module.main(["--config", str(cfg)])

    assert exc_info.value.code == 1
    assert "Error: invalid YAML in" in capsys.readouterr().err


def test_invalid_config_schema_exits_with_code_1_without_calling_model(
    tmp_path, monkeypatch, capsys
):
    monkeypatch.chdir(tmp_path)
    cfg = tmp_path / "invalid.yaml"
    cfg.write_text(
        "project:\n  name: demo\ntarget:\n  provider: openai\n",
        encoding="utf-8",
    )

    def fail_call(*args, **kwargs):
        raise AssertionError("call_model must not be called for invalid config")

    monkeypatch.setattr(main_module, "call_model", fail_call)

    with pytest.raises(SystemExit) as exc_info:
        main_module.main(["--config", str(cfg)])

    assert exc_info.value.code == 1
    err = capsys.readouterr().err
    assert "Error: invalid configuration in" in err
    assert "project.version must be a non-empty string." in err
    assert "target.provider must be one of: mock, groq, gemini" in err
    assert not (tmp_path / "reports").exists()
