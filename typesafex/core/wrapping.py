"""
Helper shared by the decorators: wrap a sync *or* async function with
``before`` / ``after`` hooks while keeping its metadata (functools.wraps).

``before(engine, args, kwargs)`` runs before the call and returns per-call
state (or ``SKIP`` to block the call, which then returns ``None``).
``after(engine, args, kwargs, result, state)`` runs after the call.
"""
from __future__ import annotations

import contextvars
import functools
import inspect
from typing import Any, Callable, Optional, Tuple, TypeVar

from typesafex.core.engine import Engine, is_check_disabled

F = TypeVar("F", bound=Callable[..., Any])
SKIP = object()

# set when a decorator blocks a call, so outer decorators know the function
# never ran and do not check its (missing) return value
_blocked: contextvars.ContextVar[bool] = contextvars.ContextVar("typesafex_blocked", default=False)

Before = Callable[[Engine, Tuple[Any, ...], dict], Any]
After = Callable[[Engine, Tuple[Any, ...], dict, Any, Any], None]


def contract_wrapper(func: F, before: Optional[Before] = None, after: Optional[After] = None) -> F:
    def start(wrapper: Callable[..., Any], args: tuple, kwargs: dict) -> Tuple[Optional[Engine], Any]:
        if is_check_disabled(wrapper):
            return None, None
        engine = Engine()
        if not engine.enabled:
            return None, None
        state = before(engine, args, kwargs) if before is not None else None
        return engine, state

    def finish(engine: Optional[Engine], args: tuple, kwargs: dict, result: Any, state: Any, blocked: bool) -> None:
        if blocked:
            _blocked.set(True)  # tell the decorators further out
        elif engine is not None and after is not None:
            after(engine, args, kwargs, result, state)

    if inspect.iscoroutinefunction(func):
        @functools.wraps(func)
        async def async_wrapper(*args: Any, **kwargs: Any) -> Any:
            engine, state = start(async_wrapper, args, kwargs)
            if state is SKIP:
                _blocked.set(True)
                return None
            token = _blocked.set(False)
            try:
                result = await func(*args, **kwargs)
                blocked = _blocked.get()
            finally:
                _blocked.reset(token)
            finish(engine, args, kwargs, result, state, blocked)
            return result
        return async_wrapper  # type: ignore[return-value]

    @functools.wraps(func)
    def wrapper(*args: Any, **kwargs: Any) -> Any:
        engine, state = start(wrapper, args, kwargs)
        if state is SKIP:
            _blocked.set(True)
            return None
        token = _blocked.set(False)
        try:
            result = func(*args, **kwargs)
            blocked = _blocked.get()
        finally:
            _blocked.reset(token)
        finish(engine, args, kwargs, result, state, blocked)
        return result
    return wrapper  # type: ignore[return-value]
