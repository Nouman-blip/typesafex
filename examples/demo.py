"""
Small demo for TypeSafeX. Run it with:

    typesafex check examples/demo.py
    typesafex check examples/demo.py --mode warn
    typesafex check examples/demo.py --ci
"""
from typing import Dict, List, Optional

from decorators.ensure_types import ensure_types
from decorators.ensures import ensures
from decorators.requires import requires
from decorators.no_check import no_check


@ensure_types
def greet(name: str, times: int) -> str:
    return f"hello, {name}! " * times


@ensure_types
def average(scores: Dict[str, List[int]]) -> Optional[float]:
    values = [s for group in scores.values() for s in group]
    return sum(values) / len(values) if values else None


@requires({"amount": [("amount > 0", lambda amount: amount > 0)]})
@ensures(("balance >= 0", lambda balance: balance >= 0))
def withdraw(balance: int, amount: int) -> int:
    return balance - amount


@no_check
@ensure_types
def unchecked(x: int) -> int:
    return x


if __name__ == "__main__":
    greet("Ada", 2)                       # ok
    greet(42, 2)                          # type violation: name must be str
    average({"math": [90, 80]})           # ok
    average({"math": [90, 80.5]})         # type violation: list items must be int
    withdraw(100, 30)                     # ok
    withdraw(100, -5)                     # precondition violation
    withdraw(10, 50)                      # postcondition violation
    unchecked("not an int")               # ignored thanks to @no_check
