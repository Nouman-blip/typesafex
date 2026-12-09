from typing import Any, Dict, FrozenSet, List, Optional, Set, Tuple, TypeVar, Union, Generic
import pytest

from contracts.type_checker import TypeChecker

T = TypeVar("T")
N = TypeVar("N", int, float)
B = TypeVar("B", bound=str)


class Box(Generic[T]):
    pass


@pytest.mark.parametrize("value, expected, ok", [
    # plain classes
    (1, int, True),
    ("1", int, False),
    (None, None, True),
    (1, None, False),
    (object(), Any, True),
    # Optional / Union
    (None, Optional[int], True),
    (3, Optional[int], True),
    ("3", Optional[int], False),
    (3, Union[int, str], True),
    (3.0, Union[int, str], False),
    (None, int | None, True),
    ("x", int | None, False),
    # List
    ([1, 2], List[int], True),
    ([1, "2"], List[int], False),
    ([], List[int], True),
    ((1,), List[int], False),
    ([1, "a"], list, True),
    ([[1], [2]], list[list[int]], True),
    ([[1], ["2"]], list[list[int]], False),
    # Dict
    ({"a": 1}, Dict[str, int], True),
    ({1: 1}, Dict[str, int], False),
    ({"a": "1"}, Dict[str, int], False),
    ({"a": [1, 2]}, dict[str, list[int]], True),
    # Set / FrozenSet
    ({1, 2}, Set[int], True),
    ({1, "2"}, set[int], False),
    ([1], Set[int], False),
    (frozenset({1}), FrozenSet[int], True),
    # Tuple
    ((1, "a"), Tuple[int, str], True),
    ((1, 2), Tuple[int, str], False),
    ((1,), Tuple[int, str], False),
    ((1, 2, 3), Tuple[int, ...], True),
    ((1, "2"), tuple[int, ...], False),
    ((), Tuple[()], True),
    # TypeVar
    ("anything", T, True),
    (1.5, N, True),
    ("x", N, False),
    ("x", B, True),
    (1, B, False),
    # custom generic
    (Box(), Box[int], True),
    (1, Box[int], False),
])
def test_valid_type(value, expected, ok):
    assert TypeChecker._valid_type(value, expected) is ok


def test_validate_args_and_return():
    def f(a: int, b: List[str], c=None) -> int:
        return 0

    assert TypeChecker.validate_args(f, 1, ["x"]) == {}
    bad = TypeChecker.validate_args(f, "1", [1])
    assert set(bad) == {"a", "b"}
    assert TypeChecker.validate_return(f, 0) == {}
    assert set(TypeChecker.validate_return(f, "0")) == {"return"}


def test_no_return_annotation_is_skipped():
    def f(a: int):
        return "x"

    assert TypeChecker.validate_func_types_and_return(f, 1, result="x") == {}
