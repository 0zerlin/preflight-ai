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