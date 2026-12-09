from typesafex.decorators.ensure_types import ensure_types
from typesafex.decorators.ensures import ensures
from typesafex.decorators.no_check import no_check
from typesafex.decorators.requires import requires


def test_no_check_on_top(strict_mode, violations):
    @no_check
    @ensure_types
    def f(x: int) -> int:
        return x

    assert f("a") == "a"
    assert violations() == []


def test_no_check_underneath(strict_mode, violations):
    @ensure_types
    @no_check
    def f(x: int) -> int:
        return x

    assert f("a") == "a"
    assert violations() == []


def test_no_check_disables_every_stacked_contract(strict_mode, violations):
    @no_check
    @requires({"x": [("x > 0", lambda x: x > 0)]})
    @ensures(("result > 0", lambda result: result > 0))
    @ensure_types
    def f(x: int) -> int:
        return x

    assert f(-1) == -1
    assert violations() == []


def test_other_functions_still_checked(strict_mode, violations):
    @ensure_types
    def g(x: int) -> int:
        return 0

    g("a")
    assert len(violations()) == 1
