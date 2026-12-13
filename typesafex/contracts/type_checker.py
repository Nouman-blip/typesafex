"""
Runtime checking of values against type hints.

Supports plain classes, ``Any``, ``None``, ``Optional``/``Union`` (including
``X | Y``), ``List``/``list``, ``Dict``/``dict``, ``Set``/``FrozenSet``,
``Tuple`` (fixed length, ``Tuple[X, ...]`` and ``Tuple[()]``), ``TypeVar``
(bound and constrained) and user-defined generics such as ``Box[int]``.
Reusable containers, including sequence, set and mapping ABCs, are checked
recursively. Iterable and Iterator hints check the outer type only.
"""
from __future__ import annotations

import functools
import inspect
import types
import typing
from collections import abc
from typing import Any, Callable, Dict, FrozenSet, List, Set, Tuple, TypeVar, Union, get_args, get_origin

# {name: [value, reason]}
Found = Dict[str, List[Any]]
_EMPTY = inspect.Signature.empty
_EMPTY_TUPLES = (Tuple[()], tuple[()])  # get_args() differs between Python versions
_SEQUENCE_ORIGINS = (list, List, abc.Sequence, abc.MutableSequence)
_SET_ORIGINS = (set, Set, frozenset, FrozenSet, abc.Set, abc.MutableSet)
_MAPPING_ORIGINS = (dict, Dict, abc.Mapping, abc.MutableMapping)


@functools.lru_cache(maxsize=4096)
def _spec(func: Callable[..., Any]) -> Tuple[inspect.Signature, Dict[str, Any]]:
    """
    Signature and resolved type hints of a function, computed once per function.
    ``typing.get_type_hints`` also resolves string annotations
    (``from __future__ import annotations``); fall back to the raw ones if it can't.
    """
    sig = inspect.signature(func)
    try:
        hints = typing.get_type_hints(func)
    except Exception:  # noqa: BLE001 - unresolvable forward references
        hints = dict(getattr(func, "__annotations__", {}))
    return sig, hints


class TypeChecker:
    @staticmethod
    def _valid_type(value: Any, expected_type: Any) -> bool:
        """Return True if ``value`` matches the type hint ``expected_type``."""
        if type(expected_type) is type:  # fast path: plain class such as int or MyModel
            return isinstance(value, expected_type)
        if expected_type is Any:
            return True
        # an annotation of `None` means the value must be None
        if expected_type is None or expected_type is type(None):
            return value is None

        # TypeVar: accept anything that satisfies its bound / constraints
        if isinstance(expected_type, TypeVar):
            if expected_type.__constraints__:
                return any(TypeChecker._valid_type(value, c) for c in expected_type.__constraints__)
            if expected_type.__bound__ is not None:
                return TypeChecker._valid_type(value, expected_type.__bound__)
            return True

        origin = get_origin(expected_type)  # e.g. list for List[int], None for plain classes
        args = get_args(expected_type)      # e.g. (int,) for List[int]

        # Union[X, Y], Optional[X] and X | Y
        if origin is Union or origin is types.UnionType:
            return any(TypeChecker._valid_type(value, arg) for arg in args)

        # Reusable sequence and set containers: recursively check their elements.
        if origin in _SEQUENCE_ORIGINS or origin in _SET_ORIGINS:
            return isinstance(value, origin) and (
                not args or all(TypeChecker._valid_type(item, args[0]) for item in value))

        # Dict[K, V] and abstract mappings
        if origin in _MAPPING_ORIGINS:
            if not isinstance(value, origin):
                return False
            if not args:
                return True
            key_type, val_type = args
            return all(TypeChecker._valid_type(k, key_type) and TypeChecker._valid_type(v, val_type)
                       for k, v in value.items())

        # Tuple[T1, T2], Tuple[T, ...], Tuple[()]
        if origin in (tuple, Tuple):
            if not isinstance(value, tuple):
                return False
            if expected_type in _EMPTY_TUPLES:
                return len(value) == 0
            if not args:
                return True
            if len(args) == 2 and args[1] is Ellipsis:
                return all(TypeChecker._valid_type(item, args[0]) for item in value)
            return len(args) == len(value) and all(
                TypeChecker._valid_type(item, type_) for item, type_ in zip(value, args, strict=True))

        # Iterable/Iterator stay outer-type-only: checking their elements could consume generators.
        # Other generics (e.g. Box[int] with class Box(Generic[T])) also check the origin only.
        if origin is not None:
            try:
                return isinstance(value, origin)
            except TypeError:
                return True

        # plain class
        try:
            return isinstance(value, expected_type)
        except TypeError:
            # not something isinstance understands (e.g. a string forward reference)
            return True

    @staticmethod
    def type_name(tp: Any) -> str:
        """Readable name of a type hint: int, List[int], Optional[str], ..."""
        if tp is None or tp is type(None):
            return "None"
        if isinstance(tp, type) and get_origin(tp) is None:
            return tp.__name__
        return repr(tp).replace("typing.", "")

    @staticmethod
    def locate_mismatch(value: Any, expected: Any, path: str) -> Tuple[str, Any, Any]:
        """
        For a value that does NOT match ``expected``, find the innermost element
        that is wrong: returns (path, expected type, actual value), e.g.
        ("scores['math'][1]", int, 80.5).
        """
        valid = TypeChecker._valid_type
        origin, args = get_origin(expected), get_args(expected)
        if args and (origin in _SEQUENCE_ORIGINS or origin in _SET_ORIGINS) and isinstance(value, origin):
            for index, item in enumerate(value):
                if not valid(item, args[0]):
                    where = f"{path}[{index}]" if origin in _SEQUENCE_ORIGINS else f"{path} item {item!r}"
                    return TypeChecker.locate_mismatch(item, args[0], where)
        if args and origin in _MAPPING_ORIGINS and isinstance(value, origin):
            key_type, val_type = args
            for k, v in value.items():
                if not valid(k, key_type):
                    return f"{path} key {k!r}", key_type, k
                if not valid(v, val_type):
                    return TypeChecker.locate_mismatch(v, val_type, f"{path}[{k!r}]")
        if args and isinstance(value, tuple) and origin in (tuple, Tuple):
            item_types = [args[0]] * len(value) if (len(args) == 2 and args[1] is Ellipsis) else list(args)
            if len(item_types) == len(value):
                for index, (item, type_) in enumerate(zip(value, item_types, strict=True)):
                    if not valid(item, type_):
                        return TypeChecker.locate_mismatch(item, type_, f"{path}[{index}]")
        return path, expected, value

    @staticmethod
    def explain(value: Any, expected: Any, name: str) -> str:
        """Human readable reason, pointing at the exact element that is wrong."""
        where, inner_type, inner_value = TypeChecker.locate_mismatch(value, expected, name)
        name_ = TypeChecker.type_name
        reason = f"{where}: expected {name_(inner_type)}, got {type(inner_value).__name__} ({inner_value!r})"
        if where != name:
            reason += f" in {name}: {name_(expected)}"
        return reason

    @staticmethod
    def validate_args(func: Callable[..., Any], *args: Any, **kwargs: Any) -> Found:
        """Check a call's arguments against the annotations: {arg_name: [value, reason]}."""
        sig, hints = _spec(func)
        bound = sig.bind(*args, **kwargs)
        found: Found = {}
        for name, value in bound.arguments.items():
            if name in hints and name != "return":
                expected = hints[name]
                if not TypeChecker._valid_type(value, expected):
                    found[name] = [value, f"Argument {TypeChecker.explain(value, expected, name)}"]
        return found

    @staticmethod
    def validate_return(func: Callable[..., Any], result: Any) -> Found:
        """Check a return value against the return annotation (skipped if there is none)."""
        sig, hints = _spec(func)
        if sig.return_annotation is _EMPTY:
            return {}
        expected = hints.get("return", sig.return_annotation)
        if TypeChecker._valid_type(result, expected):
            return {}
        return {"return": [result, f"Return value {TypeChecker.explain(result, expected, 'return')}"]}

    @staticmethod
    def validate_func_types_and_return(func: Callable[..., Any], *args: Any, result: Any, **kwargs: Any) -> Found:
        """Check both the arguments and the return value of one call."""
        found = TypeChecker.validate_return(func, result)
        found.update(TypeChecker.validate_args(func, *args, **kwargs))
        return found
