from collections import UserDict, UserList, abc
from types import MappingProxyType
from typing import (
    AbstractSet,
    Any,
    Dict,
    FrozenSet,
    Generic,
    Iterable,
    Iterator,
    List,
    Mapping,
    MutableMapping,
    MutableSequence,
    Optional,
    Sequence,
    Set,
    Tuple,
    TypeVar,
    Union,
)

import pytest

from typesafex.contracts.type_checker import TypeChecker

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
    ((1,), Tuple[()], False),
    ((1,), tuple[()], False),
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


@pytest.mark.parametrize("value, expected, reason", [
    (42, str, "name: expected str, got int (42)"),
    ({"math": [90, 80.5]}, Dict[str, List[int]],
     "name['math'][1]: expected int, got float (80.5) in name: Dict[str, List[int]]"),
    ({1: [1]}, Dict[str, List[int]], "name key 1: expected str, got int (1)"),
    ((1, "a"), Tuple[int, ...], "name[1]: expected int, got str ('a')"),
    ({"a"}, Set[int], "name item 'a': expected int, got str ('a')"),
    ("x", Optional[int], "name: expected Optional[int], got str ('x')"),
    (1, None, "name: expected None, got int (1)"),
])
def test_explain_points_at_the_wrong_element(value, expected, reason):
    assert TypeChecker.explain(value, expected, "name").startswith(reason)


@pytest.mark.parametrize("value, expected, ok", [
    ([1, 2], Sequence[int], True),
    (["x"], Sequence[int], False),
    ((1, "x"), Sequence[int], False),
    (range(3), Sequence[int], True),
    ("abc", Sequence[str], True),
    ("abc", Sequence[int], False),
    (b"abc", Sequence[int], True),
    (UserList([1]), MutableSequence[int], True),
    (UserList(["x"]), MutableSequence[int], False),
    ((1,), MutableSequence[int], False),
    (["x"], Sequence, True),
    (frozenset({1}), AbstractSet[int], True),
    (frozenset({"x"}), AbstractSet[int], False),
    ({"x"}, abc.MutableSet[int], False),
    (frozenset({1}), abc.MutableSet[int], False),
    ({"a": 1}, Mapping[str, int], True),
    ({1: 1}, Mapping[str, int], False),
    ({"a": "x"}, Mapping[str, int], False),
    (MappingProxyType({"a": "x"}), Mapping[str, int], False),
    (MappingProxyType({"a": 1}), MutableMapping[str, int], False),
    (UserDict({"a": "x"}), MutableMapping[str, int], False),
    ({"a": [1, "x"]}, Mapping[str, Sequence[int]], False),
    ({}, Mapping[str, int], True),
    (["x"], Iterable[int], True),
    (1, Iterable[int], False),
])
def test_abstract_container_elements(value, expected, ok):
    assert TypeChecker._valid_type(value, expected) is ok


@pytest.mark.parametrize("expected", [Iterable[int], Iterator[int]])
def test_iterable_hints_do_not_consume_generators(expected):
    values = iter(["x", 2])
    assert TypeChecker._valid_type(values, expected)
    assert next(values) == "x"
    assert next(values) == 2


@pytest.mark.parametrize("value, expected, path, inner", [
    (("x",), Sequence[int], "name[0]", "x"),
    (UserList([1, "x"]), MutableSequence[int], "name[1]", "x"),
    ({"a": [1, "x"]}, Mapping[str, Sequence[int]], "name['a'][1]", "x"),
    ({1: 2}, Mapping[str, int], "name key 1", 1),
    (frozenset({"x"}), AbstractSet[int], "name item 'x'", "x"),
    (UserDict({"a": "x"}), MutableMapping[str, int], "name['a']", "x"),
])
def test_abstract_container_mismatch_location(value, expected, path, inner):
    assert TypeChecker.locate_mismatch(value, expected, "name") == (
        path, str if path == "name key 1" else int, inner,
    )


def test_wrong_container_type_reports_outer_value():
    value = ("x",)
    assert TypeChecker.locate_mismatch(value, MutableSequence[int], "name") == (
        "name", MutableSequence[int], value,
    )
