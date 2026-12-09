"""
@requires: preconditions checked before the function runs.

    @requires(amount=lambda amount: amount > 0)
    @requires(name=("name is not empty", bool), amount=[lambda a: a > 0, lambda a: a < 1000])
    @requires({"amount": [("amount > 0", lambda amount: amount > 0)]})   # dict form

In strict mode a failed precondition blocks the call (it returns ``None``, or
raises ContractViolationError with ``raise_on_violation``). In warn mode the
function still runs.
"""
from __future__ import annotations

import inspect
from typing import Any, Callable, Dict, List, TypeVar

from typesafex.contracts.violations import Violation
from typesafex.core.wrapping import SKIP, contract_wrapper
from typesafex.decorators import conditions as cond

F = TypeVar("F", bound=Callable[..., Any])


def requires(*groups: Dict[str, Any], **per_argument: Any) -> Callable[[F], F]:
    specs: Dict[str, List[cond.Condition]] = {}
    for group in (*groups, per_argument):
        if not isinstance(group, dict):
            raise TypeError("@requires takes keyword arguments or dicts of {argument: condition}")
        for arg_name, spec in group.items():
            specs.setdefault(arg_name, []).extend(cond.normalize(spec))

    def decorator(func: F) -> F:
        sig = inspect.signature(func)
        unknown = set(specs) - set(sig.parameters)
        if unknown:
            raise TypeError(f"@requires on {func.__name__}: unknown argument(s) {sorted(unknown)}")

        def before(engine, args, kwargs):
            bound = sig.bind(*args, **kwargs)
            bound.apply_defaults()
            violations = [
                Violation(func=func.__name__, arg_name=arg_name, arg_val=bound.arguments[arg_name],
                          condition=label, reason=reason, location="precondition",
                          args=args, kwargs=kwargs)
                for arg_name, conds in specs.items()
                for label, reason in cond.check(conds, bound.arguments[arg_name], "Pre-condition")
            ]
            engine.handle_violations(func.__name__, violations)
            # block the call in strict mode if a precondition failed
            return SKIP if violations and engine.mode == "strict" else None

        return contract_wrapper(func, before=before)
    return decorator
