"""
--
test simplefunc type checker--> greet(name,a): return hi,name
test litte adva type functio--> greet(name:str,a:int): return hi ...
test advanced types like from typing-> greet(name:Optional[str],Dict[str, List[Any]]): return ...
more with generic type test and all types in typing

flow of this:
@ensure_types
records violations (args before the call, return after it)
check the recorded violations match what we expect
"""
import pytest


def names(violations):
    return [v["arg_name"] for v in violations()]


@pytest.mark.usefixtures("strict_mode")
class TestEnsureTypesDecorator:
    """
    Test the ensure_types decorator with various function signatures.
    """
    def test_args_simple_func(self, simple_func, violations):
        """no annotations -> nothing to check"""
        assert simple_func("Alice", 42) == "hi, Alice"
        assert simple_func(42, "Hello") == "hi, 42"
        assert violations() == []

    def test_args_advanced_func_simple_type_hints(self, advanced_func_simple_type_hints, violations):
        assert advanced_func_simple_type_hints("Alice", 42) == "hi, Alice"
        assert violations() == []

        advanced_func_simple_type_hints("Bob", "Hello")
        assert names(violations) == ["a"]

        advanced_func_simple_type_hints(42, 42)
        assert names(violations) == ["a", "name"]

    def test_return_type_violation(self, advanced_func_advanced_type_hints, violations):
        # returns a list although it declares Optional[str]
        assert advanced_func_advanced_type_hints("Alice", {"k": [1]}) == [99, 100, 101]
        assert names(violations) == ["return"]
        assert violations()[0]["contract_type"] == "type_checker"

    def test_nested_generic_argument(self, advanced_func_all_types, violations):
        advanced_func_all_types(None, {"k": [1, "x"]})
        assert violations() == []

        advanced_func_all_types("Bob", {"k": "not a list"})
        assert names(violations) == ["a"]

        advanced_func_all_types("Bob", {1: []})
        assert names(violations) == ["a", "a"]

    def test_typevar_accepts_anything(self, advanced_func_generic_type_hints, violations):
        # T is unbound so any value is fine for name; the return is a str, not a list
        advanced_func_generic_type_hints(object(), [1, 2])
        assert names(violations) == ["return"]

    def test_bad_argument_is_reported_before_function_crashes(self, violations):
        from typesafex.decorators.ensure_types import ensure_types

        @ensure_types
        def double(x: int) -> int:
            return x + 1

        with pytest.raises(TypeError):
            double("a")
        assert names(violations) == ["x"]

    def test_function_without_return_annotation_is_fine(self, violations):
        from typesafex.decorators.ensure_types import ensure_types

        @ensure_types
        def f(x: int):
            return "anything"

        f(1)
        assert violations() == []

    def test_wraps_keeps_metadata(self, advanced_func_simple_type_hints):
        assert advanced_func_simple_type_hints.__name__ == "greet"


def test_off_mode_records_nothing(off_mode, advanced_func_simple_type_hints, violations):
    advanced_func_simple_type_hints(1, 2)
    assert violations() == []


def test_warn_mode_still_records(warn_mode, advanced_func_simple_type_hints, violations):
    assert advanced_func_simple_type_hints(1, 2) == "hi, 1"
    assert len(violations()) == 1
    assert violations()[0]["mode"] == "warn"
