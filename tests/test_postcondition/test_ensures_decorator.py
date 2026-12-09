from typesafex.decorators.ensures import ensures


@ensures(("result >= 0", lambda result: result >= 0),
         ("result is int", lambda result: isinstance(result, int)))
def withdraw(balance, amount):
    return balance - amount


def test_passing_postcondition(strict_mode, violations):
    assert withdraw(10, 3) == 7
    assert violations() == []


def test_failing_postcondition_is_reported_and_result_returned(strict_mode, violations):
    assert withdraw(3, 10) == -7
    [v] = violations()
    assert v["contract_type"] == "postcondition"
    assert v["reason"] == "Post-condition failed: result >= 0"


def test_multiple_failures(strict_mode, violations):
    withdraw(1.0, 5)
    assert len(violations()) == 2


def test_error_inside_condition(strict_mode, violations):
    @ensures(("len(result) > 0", lambda result: len(result) > 0))
    def f():
        return 5

    assert f() == 5
    assert "Error in post-condition" in violations()[0]["reason"]


def test_off_mode(off_mode, violations):
    withdraw(3, 10)
    assert violations() == []
