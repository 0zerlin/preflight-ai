import pytest
import yaml

from src import init_cmd
from src import main as main_module


@pytest.mark.parametrize(
    "provider,kwargs",
    [
        ("mock", {}),
        ("groq", {"model": "openai/gpt-oss-20b"}),
        ("gemini", {"model": "gemini-2.0-flash"}),
        (
            "openai_compatible",
            {
                "base_url": "https://api.openai.com/v1",
                "model": "gpt-4o-mini",
                "api_key_env": "OPENAI_API_KEY",
            },
        ),
        (
            "http",
            {
                "url": "https://example.com/chat",
                "response_path": "data.reply",
            },
        ),
    ],
)
def test_build_config_passes_validate_config(provider, kwargs):
    cfg = init_cmd.build_config("demo-app", "1.0.0", provider, **kwargs)
    assert main_module.validate_config(cfg) == []


def test_run_init_creates_valid_yaml_and_supports_main_dispatch(tmp_path, monkeypatch):
    out_file = tmp_path / "config.yaml"
    answers = iter(["my-bot", "0.1.0", "mock"])
    monkeypatch.setattr("builtins.input", lambda _: next(answers))

    with pytest.raises(SystemExit) as exc_info:
        main_module.main(["init", "--output", str(out_file)])

    assert exc_info.value.code == 0
    assert out_file.is_file()
    loaded = yaml.safe_load(out_file.read_text(encoding="utf-8"))
    assert loaded["project"] == {"name": "my-bot", "version": "0.1.0"}
    assert loaded["target"]["provider"] == "mock"
    assert main_module.validate_config(loaded) == []


def test_run_init_aborts_when_file_exists_and_user_declines(tmp_path, monkeypatch, capsys):
    out_file = tmp_path / "config.yaml"
    out_file.write_text("existing: true\n", encoding="utf-8")
    monkeypatch.setattr("builtins.input", lambda _: "n")

    code = init_cmd.run_init(["--output", str(out_file)])
    captured = capsys.readouterr()

    assert code == 0
    assert "Aborted" in captured.out
    assert out_file.read_text(encoding="utf-8") == "existing: true\n"