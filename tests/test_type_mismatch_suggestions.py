import ast

import pytest

import typesafex
from typesafex.core import engine
from typesafex.plugins.test_collector import TestCollector
from typesafex.reporting.test_generator import TestGenerator


@pytest.mark.parametrize("args, kwargs", [((42,), {}), ((), {"name": 42})])
def test_type_mismatch_suggestion_executes(args, kwargs, monkeypatch, strict_mode):
    monkeypatch.setitem(engine.CONFIG, "raise_on_violation", True)

    @typesafex.ensure_types
    def greet(name: str) -> str:
        return str(name)

    stub = str(TestGenerator("greet", "name", 42, "type_checker", "type mismatch",
                             args=args, kwargs=kwargs, reason="name: expected str, got int"))
    assert "name: expected str, got int" in stub
    assert "TODO" not in stub
    ast.parse(stub)
    namespace = {"greet": greet}
    exec(stub, namespace)
    namespace["test_greet_type_checker"]()


def test_return_type_mismatch_suggestion_preserves_no_arg_call(monkeypatch, strict_mode):
    monkeypatch.setitem(engine.CONFIG, "raise_on_violation", True)

    @typesafex.ensure_types
    def answer() -> int:
        return "wrong"

    stub = str(TestGenerator("answer", "return", "wrong", "type_checker", "type mismatch",
                             args=(), kwargs={}, reason="Return value: expected int"))
    namespace = {"answer": answer}
    exec(stub, namespace)
    namespace["test_answer_type_checker"]()


def test_multiline_reason_stays_inside_comments():
    stub = str(TestGenerator("greet", "name", 42, "type_checker", "type mismatch",
                             reason="expected str\nsecond line"))
    ast.parse(stub)
    assert "second line" in stub


def test_existing_export_file_can_use_new_type_suggestion(tmp_path):
    path = tmp_path / "test_greet_type_checker.py"
    path.write_text("# existing file\n", encoding="utf-8")
    stub = str(TestGenerator("greet", "name", 42, "type_checker", "type mismatch"))
    collector = TestCollector(str(tmp_path))
    collector.on_test_generated("greet", "type_checker", True, stub)
    collector.on_test_generated("greet", "type_checker", True, stub)
    content = path.read_text(encoding="utf-8")
    ast.parse(content)
    assert content.count("def test_greet_type_checker") == 1
    assert "import pytest" in content
    assert "import typesafex" in content


def test_new_export_header_explains_strict_mode(tmp_path):
    stub = str(TestGenerator("greet", "name", 42, "type_checker", "type mismatch"))
    TestCollector(str(tmp_path)).on_test_generated("greet", "type_checker", True, stub)
    content = (tmp_path / "test_greet_type_checker.py").read_text(encoding="utf-8")
    assert 'raise_on_violation=True' in content
    ast.parse(content)


def test_precondition_suggestion_retains_expression():
    stub = str(TestGenerator("withdraw", "amount", -5, "precondition", "amount > 0",
                             args=(100, -5), kwargs={}))
    assert "assert -5 > 0" in stub
    assert "pytest.raises" not in stub
    ast.parse(stub)
