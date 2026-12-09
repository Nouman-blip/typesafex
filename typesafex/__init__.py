"""
TypeSafeX: runtime contract enforcement for Python.

    from typesafex import ensure_types, requires, ensures, no_check

    @ensure_types
    @requires(amount=lambda amount: amount > 0)
    @ensures(lambda result: result >= 0)
    def withdraw(balance: int, amount: int) -> int:
        return balance - amount
"""
from typesafex.contracts.violations import ContractViolationError, Violation
from typesafex.core.engine import configure, get_session_violations, reset_session
from typesafex.decorators.ensure_types import ensure_types
from typesafex.decorators.ensures import ensures
from typesafex.decorators.no_check import no_check
from typesafex.decorators.requires import requires

__version__ = "0.2.0"

__all__ = [
    "ContractViolationError",
    "Violation",
    "configure",
    "ensure_types",
    "ensures",
    "get_session_violations",
    "no_check",
    "requires",
    "reset_session",
    "__version__",
]
