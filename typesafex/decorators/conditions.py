"""
Normalises the different ways a condition can be written into
``(label, predicate)`` pairs.

    lambda x: x > 0                       -> ("<source of the lambda>", predicate)
    ("x must be positive", lambda x: ...) -> as given
    [cond, cond, ...]                     -> several conditions
"""
from __future__ import annotations

import ast
import functools
import linecache
import os
from typing import Any, Callable, List, Optional, Tuple

Condition = Tuple[str, Callable[[Any], Any]]


@functools.lru_cache(maxsize=256)
def _parse_file(filename: str, mtime: float) -> Optional[ast.Module]:
    try:
        return ast.parse("".join(linecache.getlines(filename)))
    except (SyntaxError, ValueError):
        return None


def describe(predicate: Callable[..., Any]) -> str:
    """
    Readable label for a predicate: its name, or for a lambda the source of its
    body (``lambda amount: amount > 0`` -> ``amount > 0``). Several lambdas on
    one line are told apart by argument names and, on Python 3.11+, by the
    column positions recorded in the code object.
    """
    name = getattr(predicate, "__name__", repr(predicate))
    code = getattr(predicate, "__code__", None)
    if name != "<lambda>" or code is None:
        return name
    filename = code.co_filename
    try:
        mtime = os.path.getmtime(filename)
    except OSError:
        return name
    tree = _parse_file(filename, mtime)
    if tree is None:
        return name

    arg_names = list(code.co_varnames[: code.co_argcount])
    candidates = [
        node for node in ast.walk(tree)
        if isinstance(node, ast.Lambda) and node.lineno == code.co_firstlineno
        and [a.arg for a in node.args.args] == arg_names
    ]
    if len(candidates) > 1 and hasattr(code, "co_positions"):
        # skip zero-width entries (e.g. the RESUME instruction at column 0)
        cols = [col for line, _, col, end in code.co_positions()
                if line == code.co_firstlineno and col is not None and end is not None and end > col]
        if cols:
            first_col = min(cols)
            candidates = [n for n in candidates
                          if n.body.col_offset <= first_col < (n.body.end_col_offset or 0)]
    if len(candidates) != 1:
        return name
    return ast.unparse(candidates[0].body)


def parameter_name(predicate: Callable[..., Any]) -> Optional[str]:
    """
    The name a one-argument predicate gives the value it checks
    (``lambda balance: balance >= 0`` -> ``balance``), or None when it is not a
    plain function of exactly one positional argument.
    """
    code = getattr(predicate, "__code__", None)
    if code is None or code.co_argcount != 1:
        return None
    return code.co_varnames[0]


def normalize(spec: Any) -> List[Condition]:
    if callable(spec):
        return [(describe(spec), spec)]
    if isinstance(spec, tuple) and len(spec) == 2 and isinstance(spec[0], str) and callable(spec[1]):
        return [spec]
    if isinstance(spec, (list, tuple)):
        out: List[Condition] = []
        for item in spec:
            out.extend(normalize(item))
        return out
    raise TypeError(
        "A condition must be a callable, a (label, callable) tuple or a list of those, "
        f"got {spec!r}"
    )


def check(conditions: List[Condition], value: Any, kind: str) -> List[Tuple[str, str]]:
    """Run predicates on value; return (label, reason) for each failure."""
    failed = []
    for label, predicate in conditions:
        try:
            if predicate(value):
                continue
            reason = f"{kind} failed: {label}"
        except Exception as e:  # noqa: BLE001 - a broken condition is a violation too
            reason = f"Error in {kind.lower()} '{label}': {type(e).__name__}: {e}"
        failed.append((label, reason))
    return failed
