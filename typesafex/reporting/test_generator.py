"""
Turns a contract violation into a suggested regression test, e.g.

    def test_withdraw_precondition():
        # TypeSafeX: withdraw(100, -5) broke its precondition 'amount > 0'
        result = withdraw(100, -5)
        assert -5 > 0
"""
from __future__ import annotations

import re
import warnings
from typing import Any, Mapping, Optional, Sequence


class TestGenerator:
    __test__ = False  # not a pytest test class

    def __init__(self, func_name: str, arg_name: Optional[str], arg_val: Any, location: str,
                 condition: str, args: Optional[Sequence[Any]] = None,
                 kwargs: Optional[Mapping[str, Any]] = None, reason: str = "") -> None:
        self.func_name = func_name
        self.arg_name = arg_name
        self.arg_val = repr(arg_val)
        self.location = location
        self.reason = reason
        if args is None and kwargs is None:
            call_args = [self.arg_val]
        else:
            call_args = [repr(a) for a in (args or ())]
            call_args += [f"{k}={v!r}" for k, v in (kwargs or {}).items()]
        self.call = f"{func_name}({', '.join(call_args)})"

        condition = condition or ""
        if arg_name and arg_name != "result":
            # use a function replacement so backslashes in repr() are kept literally
            condition = re.sub(rf"\b{re.escape(str(arg_name))}\b", lambda _m: self.arg_val, condition)
        self.condition = condition

    @staticmethod
    def _is_expression(text: str) -> bool:
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore", SyntaxWarning)
                compile(text, "<condition>", "eval")
            return bool(text.strip())
        except SyntaxError:
            return False

    def __str__(self) -> str:
        what = self.reason or self.condition
        if self.location == "type_checker":
            description = " ".join(what.splitlines())
            return (f"\n\ndef test_{self.func_name}_{self.location}():\n"
                    f"    # TypeSafeX: {self.call} -> {description}\n"
                    "    # Requires strict mode with raise_on_violation=True.\n"
                    "    import pytest\n"
                    "    import typesafex\n\n"
                    "    with pytest.raises(typesafex.ContractViolationError):\n"
                    f"        {self.call}\n")
        if self._is_expression(self.condition):
            check = f"    assert {self.condition}\n"
        else:
            # not a Python expression (e.g. "type mismatch"): leave a TODO that still parses
            check = "    assert False, 'TODO: write the expected behaviour'\n"
        return (f"\n\ndef test_{self.func_name}_{self.location}():\n"
                f"    # TypeSafeX: {self.call} -> {what}\n"
                f"    result = {self.call}\n"
                f"{check}")
