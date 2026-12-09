"""
@no_check: switch every TypeSafeX contract off for one function, whichever
order it is stacked in.

    @no_check                 @ensure_types
    @ensure_types             @no_check
    def f(x: int): ...        def f(x: int): ...
"""
from __future__ import annotations

from typing import Any, Callable, TypeVar

from typesafex.core.engine import NO_CHECK_ATTR

F = TypeVar("F", bound=Callable[..., Any])


def no_check(func: F) -> F:
    target: Any = func
    while target is not None:
        try:
            setattr(target, NO_CHECK_ATTR, True)
        except (AttributeError, TypeError):
            break
        target = getattr(target, "__wrapped__", None)
    return func
