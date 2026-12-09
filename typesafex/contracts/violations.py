from __future__ import annotations

from typing import Any, Mapping, Optional, Sequence


class Violation:
    """A single broken contract: a wrong type, a failed pre- or postcondition."""

    def __init__(self,
                 func: str,
                 reason: str,
                 location: str,
                 arg_name: Optional[str] = None,
                 arg_val: Any = None,
                 condition: str = "",
                 args: Sequence[Any] = (),
                 kwargs: Optional[Mapping[str, Any]] = None,
                 value_name: Optional[str] = None) -> None:
        self.func = func
        self.arg_name = arg_name
        self.arg_val = arg_val
        self.condition = condition
        self.reason = reason
        self.location = location
        self.args = tuple(args)
        self.kwargs = dict(kwargs or {})
        # the name the condition uses for the checked value, e.g. "balance" in
        # ``lambda balance: balance >= 0``; None when it is not known
        self.value_name = value_name

    @property
    def call(self) -> str:
        parts = [repr(a) for a in self.args] + [f"{k}={v!r}" for k, v in self.kwargs.items()]
        return f"{self.func}({', '.join(parts)})"

    def to_dict(self) -> dict:
        return {
            "func_name": self.func,
            "contract_type": self.location,
            "reason": self.reason,
            "condition": self.condition,
            "arg_name": self.arg_name,
            "arg_val": self.arg_val,
            "args": self.args,
            "kwargs": self.kwargs,
        }

    def __str__(self) -> str:
        return f"[{self.location}] {self.call}: {self.reason}"

    def __repr__(self) -> str:
        return (f"Violation(func={self.func!r}, location={self.location!r}, "
                f"arg_name={self.arg_name!r}, reason={self.reason!r})")


class ContractViolationError(Exception):
    """Raised in strict mode when ``raise_on_violation`` is enabled."""

    def __init__(self, violations: Sequence[Violation]) -> None:
        self.violations = list(violations)
        super().__init__("; ".join(str(v) for v in self.violations))
