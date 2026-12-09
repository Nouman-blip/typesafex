"""
@ensures: postconditions checked on the return value.

    @ensures(lambda result: result >= 0)
    @ensures(("balance never negative", lambda balance: balance >= 0))

The result is always returned (or ContractViolationError is raised in strict
mode with ``raise_on_violation``).
"""
from __future__ import annotations

from typing import Any, Callable, TypeVar

from typesafex.contracts.violations import Violation
from typesafex.core.wrapping import contract_wrapper
from typesafex.decorators import conditions as cond

F = TypeVar("F", bound=Callable[..., Any])


def ensures(*specs: Any) -> Callable[[F], F]:
    conditions = cond.normalize(list(specs))

    # each condition with the name its predicate gives the return value
    named = [(condition, cond.parameter_name(condition[1])) for condition in conditions]

    def decorator(func: F) -> F:
        def after(engine, args, kwargs, result, _state) -> None:
            violations = [
                Violation(func=func.__name__, arg_name="result", arg_val=result, condition=label,
                          reason=reason, location="postcondition", args=args, kwargs=kwargs,
                          value_name=value_name)
                for condition, value_name in named
                for label, reason in cond.check([condition], result, "Post-condition")
            ]
            engine.handle_violations(func.__name__, violations)

        return contract_wrapper(func, after=after)
    return decorator
