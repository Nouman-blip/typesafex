import ast

from config.loader import DEFAULT_CONFIG, load_config, merge_dicts
from reporting.test_generator import TestGenerator


def test_defaults_are_real_booleans():
    assert DEFAULT_CONFIG["plugins"]["enabled"] is True
    assert DEFAULT_CONFIG["test_generation"]["export_test_stub"] is False
    assert DEFAULT_CONFIG["reporting"]["export_report"] is False


def test_merge_is_recursive_and_does_not_mutate_defaults():
    merged = merge_dicts(DEFAULT_CONFIG, {"mode": "warn", "reporting": {"export_report": True}})
    assert merged["mode"] == "warn"
    assert merged["reporting"]["export_report"] is True
    assert merged["reporting"]["json_file_path"] == "reports/violations.json"
    assert DEFAULT_CONFIG["reporting"]["export_report"] is False


def test_falls_back_to_defaults_without_a_config_file(tmp_path, monkeypatch):
    import config.loader as loader
    monkeypatch.setattr(loader, "CONFIG_PATHS", [str(tmp_path / "missing.yaml")])
    cfg = load_config()
    assert cfg == DEFAULT_CONFIG and cfg is not DEFAULT_CONFIG


def test_reads_project_config(tmp_path, monkeypatch):
    import config.loader as loader
    path = tmp_path / ".typesafex.yaml"
    path.write_text("mode: warn\n")
    monkeypatch.setattr(loader, "CONFIG_PATHS", [str(path)])
    assert load_config()["mode"] == "warn"


def test_generated_stub_is_valid_python():
    for condition in ["amount > 0", "type mismatch", ""]:
        stub = TestGenerator("deposit", "amount", -5, "precondition", condition)
        ast.parse(str(stub))
    assert "assert -5 > 0" in str(TestGenerator("deposit", "amount", -5, "precondition", "amount > 0"))


def test_generator_without_arg_name():
    stub = TestGenerator("f", None, 1, "postcondition", "result >= 0")
    assert "assert result >= 0" in str(stub)
