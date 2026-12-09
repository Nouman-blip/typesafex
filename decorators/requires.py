# @requires decorator logic

"""
you specify preconditions like @requires(state=open). if the condition not met
the function won't run, preventing invalid states.

usage:
    @requires({
        "amount": [("amount > 0", lambda amount: amount > 0)],
        "name":   [("name is not empty", lambda name: bool(name))],
    })
    def deposit(name, amount): ...

In strict mode a failing precondition blocks the call (it returns None).
In warn/off mode the function still runs.
"""
from functools import wraps
from contracts.violations import Violation
from core.engine import Engine, is_check_disabled
import inspect


def requires(*conditions):
    def requires_decorator(func):
        sig = inspect.signature(func)

        @wraps(func)
        def wrapper(*args, **kwargs):
            if is_check_disabled(wrapper):
                return func(*args, **kwargs)
            engine = Engine()
            violations = []
            bound = sig.bind(*args, **kwargs)
            bound.apply_defaults()
            arguments_ = bound.arguments

            # each condition group is a dict {arg_name: [(label, predicate), ...]}
            for group in conditions:
                for arg_name, cond_list in group.items():
                    if arg_name not in arguments_:
                        continue
                    value = arguments_[arg_name]
                    for label, predicate in cond_list:
                        try:
                            passed = predicate(value)
                            reason = f"Pre-condition failed: {label}"
                        except Exception as e:
                            passed = False
                            reason = f"Error in pre-condition '{label}': {e}"
                        if not passed:
                            violations.append(Violation(
                                func=func.__name__,
                                arg_name=arg_name,
                                arg_val=value,
                                condition=label,
                                reason=reason,
                                location='precondition',
                                args=args,
                                kwargs=kwargs
                            ))

            engine.handle_violations(func.__name__, violations)
            # block func call in strict mode if a precondition failed
            if violations and engine._mode == "strict":
                return None
            return func(*args, **kwargs)
        return wrapper
    return requires_decorator
