import pytest

from typesafex.decorators.requires import requires

calls = []


@requires({
    "amount": [("amount > 0", lambda amount: amount > 0),
               ("amount < 1000", lambda amount: amount < 1000)],
    "name": [("name is not empty", lambda name: bool(name))],
})
def deposit(name, amount, note="x"):
    calls.append((name, amount))
    return amount


@pytest.fixture(autouse=True)
def clear_calls():
    calls.clear()


def test_passing_preconditions_run_the_function(strict_mode, violations):
    assert deposit("ana", 10) == 10
    assert calls == [("ana", 10)]
    assert violations() == []


def test_failing_precondition_blocks_call_in_strict(strict_mode, violations):
    assert deposit("ana", -1) is None
    assert calls == []
    [v] = violations()
    assert v["contract_type"] == "precondition"
    assert v["arg_name"] == "amount"
    assert "amount > 0" in v["reason"]


def test_every_failed_condition_is_reported(strict_mode, violations):
    deposit("", 5000)
    reasons = sorted(v["reason"] for v in violations())
    assert reasons == ["Pre-condition failed: amount < 1000",
                       "Pre-condition failed: name is not empty"]


def test_warn_mode_reports_but_still_runs(warn_mode, violations):
    assert deposit("ana", -1) == -1
    assert calls == [("ana", -1)]
    assert len(violations()) == 1


def test_off_mode(off_mode, violations):
    assert deposit("ana", -1) == -1
    assert violations() == []


def test_each_predicate_runs_once(strict_mode):
    seen = []

    @requires({"x": [("x is recorded", lambda x: seen.append(x) or False)]})
    def f(x):
        return x

    f(1)
    assert seen == [1]


def test_predicate_error_is_a_violation(strict_mode, violations):
    @requires({"x": [("x.upper()", lambda x: x.upper())]})
    def f(x):
        return x

    assert f(3) is None
    assert "Error in pre-condition" in violations()[0]["reason"]


def test_keyword_and_default_arguments(strict_mode, violations):
    @requires({"flag": [("flag is True", lambda flag: flag is True)]})
    def f(a, flag=False):
        return a

    assert f(1, flag=True) == 1
    assert f(1) is None
    assert len(violations()) == 1
