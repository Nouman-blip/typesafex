import ast

from typesafex.config.loader import DEFAULT_CONFIG, load_config, merge_dicts
from typesafex.reporting.test_generator import TestGenerator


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
    import typesafex.config.loader as loader
    monkeypatch.setattr(loader, "CONFIG_PATHS", [str(tmp_path / "missing.yaml")])
    cfg = load_config()
    assert cfg == DEFAULT_CONFIG and cfg is not DEFAULT_CONFIG


def test_reads_project_config(tmp_path, monkeypatch):
    import typesafex.config.loader as loader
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


def test_postcondition_stub_refers_to_result_not_the_lambda_parameter():
    stub = str(TestGenerator("withdraw", "result", -40, "postcondition", "balance >= 0",
                             args=(10, 50), value_name="balance"))
    tree = ast.parse(stub)
    assert "result = withdraw(10, 50)" in stub
    assert "assert result >= 0" in stub
    names = {node.id for node in ast.walk(tree) if isinstance(node, ast.Name)}
    assert "balance" not in names


def test_postcondition_rename_leaves_attributes_and_prose_alone():
    stub = str(TestGenerator("f", "result", 1, "postcondition", "acct.balance >= balance",
                             value_name="balance"))
    assert "assert acct.balance >= result" in stub
    prose = str(TestGenerator("f", "result", 1, "postcondition", "balance never negative",
                              value_name="balance"))
    assert "balance never negative" in prose
    ast.parse(prose)


def test_generated_stub_uses_the_full_call():
    stub = str(TestGenerator("withdraw", "amount", -5, "precondition", "amount > 0",
                             args=(100,), kwargs={"amount": -5}, reason="Pre-condition failed: amount > 0"))
    assert "result = withdraw(100, amount=-5)" in stub
    assert "assert -5 > 0" in stub
    ast.parse(stub)


def test_describe_lambda_labels():
    from typesafex.decorators.conditions import describe

    def named(x):
        return x

    assert describe(lambda amount: amount > 0) == "amount > 0"
    assert describe(named) == "named"
    first, second = [lambda a: a > 0, lambda b: b < 10]
    assert (describe(first), describe(second)) == ("a > 0", "b < 10")


def test_describe_same_args_on_one_line():
    import sys

    import pytest

    from typesafex.decorators.conditions import describe
    if sys.version_info < (3, 11):
        pytest.skip("column positions need Python 3.11+")
    low, high = [lambda a: a > 0, lambda a: a < 10_000]
    assert (describe(low), describe(high)) == ("a > 0", "a < 10000")


def test_rejects_non_mapping_config(tmp_path, monkeypatch):
    import pytest

    import typesafex.config.loader as loader
    path = tmp_path / ".typesafex.yaml"
    path.write_text("- just\n- a list\n")
    monkeypatch.setattr(loader, "CONFIG_PATHS", [str(path)])
    with pytest.raises(ValueError):
        load_config()
