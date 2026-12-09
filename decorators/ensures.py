# @enusres decorator logic

'''
you define what must be true after function execution e.g, @ensures(balance>=0)
if violated, you get a detailed report.

usage:
    @ensures(("result must be positive", lambda result: result > 0))
    def deposit(amount): ...
'''
from functools import wraps
from contracts.violations import Violation
from core.engine import Engine, is_check_disabled


def ensures(*conditions):
    def ensures_decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            result = func(*args, **kwargs)
            if is_check_disabled(wrapper):
                return result
            engine = Engine()
            violations = []
            # loop over the conditions and checking if violate the function post condition
            # format of each condition is a tuple (label, callable)
            for label, condition in conditions:
                try:
                    passed = condition(result)
                    reason = f"Post-condition failed: {label}"
                except Exception as e:
                    passed = False
                    reason = f"Error in post-condition '{label}': {e}"
                if not passed:
                    violations.append(Violation(
                        func=func.__name__,
                        arg_name="result",
                        arg_val=result,
                        condition=label,
                        reason=reason,
                        location="postcondition",
                        args=args,
                        kwargs=kwargs,
                    ))
            engine.handle_violations(func.__name__, violations)
            return result
        return wrapper
    return ensures_decorator
