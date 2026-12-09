"""
@ensure_types: check arguments and the return value against the type hints.

Arguments are checked *before* the call (so a bad argument is reported even if
it would crash the function) and the return value after it. Works on regular
and ``async`` functions.
"""
from __future__ import annotations

from typing import Any, Callable, Dict, List, TypeVar

from typesafex.contracts.type_checker import TypeChecker
from typesafex.contracts.violations import Violation
from typesafex.core.wrapping import contract_wrapper

F = TypeVar("F", bound=Callable[..., Any])


def _to_violations(func: Callable[..., Any], found: Dict[str, List[Any]], args: tuple, kwargs: dict) -> List[Violation]:
    return [
        Violation(func=func.__name__, arg_name=name, arg_val=value, condition="type mismatch",
                  reason=reason, location="type_checker", args=args, kwargs=kwargs)
        for name, (value, reason) in found.items()
    ]


def ensure_types(func: F) -> F:
    def before(engine, args, kwargs) -> bool:
        found = TypeChecker.validate_args(func, *args, **kwargs)
        if found:
            engine.handle_violations(func.__name__, _to_violations(func, found, args, kwargs))
        # per-call state: did the arguments fail? (then on_pass is not sent)
        return bool(found)

    def after(engine, args, kwargs, result, args_failed: bool) -> None:
        found = TypeChecker.validate_return(func, result)
        if found or not args_failed:
            engine.handle_violations(func.__name__, _to_violations(func, found, args, kwargs))

    return contract_wrapper(func, before, after)
