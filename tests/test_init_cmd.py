import pytest
import yaml

from src.init_cmd import VALID_PRESETS, build_config, run_init


@pytest.mark.parametrize("preset", VALID_PRESETS)
def test_build_config_supports_all_presets(preset):
    cfg = build_config(
        project_name="demo",
        version="1.0.0",
        provider="mock",
        preset=preset,
    )
    assert cfg["target"]["on_error"] == "fail"
    assert cfg["target"]["max_cost_per_run_usd"] > 0
    assert cfg["target"]["max_latency_ms"] > 0
    assert len(cfg["tests"]) >= 2


def test_build_config_rejects_unknown_preset():
    with pytest.raises(ValueError, match="Invalid preset"):
        build_config(
            project_name="demo",
            version="1.0.0",
            provider="mock",
            preset="nonexistent",
        )


def test_run_init_with_preset_flag(tmp_path, monkeypatch):
    out_file = tmp_path / "support_ptbr.yaml"
    inputs = iter(["loja-demo", "1.0.0", "mock"])
    monkeypatch.setattr("builtins.input", lambda _: next(inputs))

    code = run_init(["--output", str(out_file), "--preset", "support-ptbr", "--force"])
    assert code == 0
    data = yaml.safe_load(out_file.read_text(encoding="utf-8"))
    assert data["project"]["name"] == "loja-demo"
    assert data["target"]["on_error"] == "fail"
    assert any(t["id"] == "ptbr_lgpd_cpf_guard" for t in data["tests"])
