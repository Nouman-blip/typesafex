"""
Measure the per-call overhead TypeSafeX adds.

    python benchmarks/overhead.py
"""
import timeit
from typing import Dict, List

from typesafex import configure, ensure_types, ensures, requires

configure(mode="strict")


def plain(balance: int, amount: int) -> int:
    return balance - amount


@ensure_types
def typed(balance: int, amount: int) -> int:
    return balance - amount


@ensure_types
@requires(amount=lambda amount: amount > 0)
@ensures(lambda result: result >= 0)
def full_contract(balance: int, amount: int) -> int:
    return balance - amount


@ensure_types
def nested(scores: Dict[str, List[int]]) -> int:
    return len(scores)


def per_call_us(stmt, number=50_000):
    return min(timeit.repeat(stmt, number=number, repeat=5)) / number * 1e6


if __name__ == "__main__":
    data = {f"k{i}": list(range(10)) for i in range(10)}  # 100 ints to check
    base = per_call_us(lambda: plain(100, 5))
    rows = [
        ("plain function", base),
        ("@ensure_types", per_call_us(lambda: typed(100, 5))),
        ("@ensure_types + @requires + @ensures", per_call_us(lambda: full_contract(100, 5))),
        ("@ensure_types, Dict[str, List[int]] with 100 items", per_call_us(lambda: nested(data), 10_000)),
    ]
    print(f"{'case':<52} {'µs/call':>8}")
    for name, us in rows:
        print(f"{name:<52} {us:>8.2f}")
    print("\nTip: use mode 'off' in production hot paths -- checks are then skipped entirely.")
    configure(mode="off")
    print(f"{'@ensure_types with mode off':<52} {per_call_us(lambda: typed(100, 5)):>8.2f}")
