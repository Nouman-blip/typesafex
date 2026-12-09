"""
TypeSafeX demo. Try:

    typesafex check examples/demo.py
    typesafex check examples/demo.py --mode warn
    typesafex check examples/demo.py --ci --report
"""
import asyncio
from typing import Dict, List, Optional

from typesafex import ensure_types, ensures, no_check, requires


@ensure_types
def greet(name: str, times: int = 1) -> str:
    return f"hello, {name}! " * times


@ensure_types
def average(scores: Dict[str, List[int]]) -> Optional[float]:
    values = [s for group in scores.values() for s in group]
    return sum(values) / len(values) if values else None


@ensure_types
@requires(amount=lambda amount: amount > 0)
@ensures(lambda balance: balance >= 0)
def withdraw(balance: int, amount: int) -> int:
    return balance - amount


@ensure_types
@ensures(lambda result: 0 <= result <= 100)
async def fetch_score(user_id: int) -> int:
    await asyncio.sleep(0)
    return user_id * 10


@no_check
@ensure_types
def legacy(x: int) -> int:
    return x


if __name__ == "__main__":
    greet("Ada")                          # ok
    greet(42)                             # type violation: name must be str
    average({"math": [90, 80]})           # ok
    average({"math": [90, 80.5]})         # type violation: list items must be int
    withdraw(100, 30)                     # ok
    withdraw(100, -5)                     # precondition violation (call is blocked)
    withdraw(10, 50)                      # postcondition violation
    asyncio.run(fetch_score(3))           # ok
    asyncio.run(fetch_score(42))          # async postcondition violation
    legacy("not an int")                  # ignored thanks to @no_check
