# @ensure_types decorator logic

'''
The decorator function. when it runs, TypeSafeX checks if arguments and types
matche exact annonations. if not, it logs or blocks the execution depending on
mode.

Arguments are checked *before* the function runs (so a bad argument is reported
even if it would crash the function) and the return value is checked after.
'''
from contracts.type_checker import TypeChecker
from contracts.violations import Violation
from core.engine import Engine, is_check_disabled
from functools import wraps


def _to_violations(func, found: dict, args, kwargs) -> list:
    return [
        Violation(
            func=func.__name__,
            arg_name=name,
            arg_val=value,
            condition="type mismatch",
            reason=reason,
            location='type_checker',
            args=args,
            kwargs=kwargs,
        )
        for name, (value, reason) in found.items()
    ]


def ensure_types(func):
    @wraps(func)
    def wrapper(*args, **kwargs):
        if is_check_disabled(wrapper):
            return func(*args, **kwargs)
        engine = Engine()
        # check arguments before the call, so they are reported even if the call crashes
        arg_violations = TypeChecker.validate_args(func, *args, **kwargs)
        if arg_violations:
            engine.handle_violations(func.__name__, _to_violations(func, arg_violations, args, kwargs))
        # calling function, then check the return value
        result = func(*args, **kwargs)
        return_violations = TypeChecker.validate_return(func, result)
        if return_violations or not arg_violations:
            # an empty list tells plugins the call passed (on_pass)
            engine.handle_violations(func.__name__, _to_violations(func, return_violations, args, kwargs))
        return result
    return wrapper
