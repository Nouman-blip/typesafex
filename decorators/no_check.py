# @no_check decorator logic

'''
it controls runtime contract enforcement. For specific function, it disables 
all runtime contract checks(such as @ensure_types, @requires, @ensures).

It works whichever order it is stacked in:

    @no_check                 @ensure_types
    @ensure_types             @no_check
    def f(x: int): ...        def f(x: int): ...
'''
from core.engine import NO_CHECK_ATTR


def no_check(func):
    """
    Decorator to disable runtime contract checks for a specific function.
    It marks the function (and every wrapper beneath it) so the contract
    decorators skip their checks.
    """
    target = func
    while target is not None:
        try:
            setattr(target, NO_CHECK_ATTR, True)
        except (AttributeError, TypeError):
            break
        target = getattr(target, "__wrapped__", None)
    return func
