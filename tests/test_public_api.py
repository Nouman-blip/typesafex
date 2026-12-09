"""The public API: `from typesafex import ...`"""
import asyncio
import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

import typesafex
from typesafex import ContractViolationError, configure, ensure_types, ensures, no_check, requires
from typesafex.core import engine as engine_module


@pytest.fixture
def restore_config():
    saved = json.loads(json.dumps(engine_module.CONFIG))
    yield
    engine_module.CONFIG.clear()
    engine_module.CONFIG.update(saved)


def test_public_exports():
    assert typesafex.__version__
    for name in typesafex.__all__:
        assert hasattr(typesafex, name)


# ---- keyword / bare-callable condition syntax -------------------------------------------------

def test_requires_keyword_syntax_with_auto_label(strict_mode, violations):
    @requires(amount=lambda amount: amount > 0)
    def deposit(amount):
        return amount

    assert deposit(5) == 5
    assert deposit(-1) is None
    assert violations()[0]["reason"] == "Pre-condition failed: amount > 0"


def test_requires_accepts_named_functions_and_lists(strict_mode, violations):
    def is_positive(x):
        return x > 0

    @requires(x=[is_positive, ("x is small", lambda x: x < 10)])
    def f(x):
        return x

    f(50)
    f(-50)
    assert [v["condition"] for v in violations()] == ["x is small", "is_positive"]


def test_requires_rejects_unknown_argument():
    with pytest.raises(TypeError, match="unknown argument"):
        @requires(nope=lambda nope: True)
        def f(x):
            return x


def test_requires_rejects_bad_condition():
    with pytest.raises(TypeError, match="condition must be"):
        requires(x=42)


def test_ensures_bare_callable(strict_mode, violations):
    @ensures(lambda result: result >= 0)
    def sub(a, b):
        return a - b

    assert sub(1, 5) == -4
    assert violations()[0]["condition"] == "result >= 0"


def test_ensures_stub_uses_result_whatever_the_lambda_calls_it(strict_mode, violations, monkeypatch):
    stubs = []
    real = engine_module.TestGenerator

    def capture(*args, **kwargs):
        stub = real(*args, **kwargs)
        stubs.append(str(stub))
        return stub

    monkeypatch.setattr(engine_module, "TestGenerator", capture)

    @ensures(lambda balance: balance >= 0)
    def withdraw(balance, amount):
        return balance - amount

    assert withdraw(10, 50) == -40
    assert violations()[0]["condition"] == "balance >= 0"
    assert "assert result >= 0" in stubs[0]


def test_ensures_keeps_each_conditions_own_name_when_labels_match(strict_mode, violations, monkeypatch):
    stubs = []
    real = engine_module.TestGenerator

    def capture(*args, **kwargs):
        stubs.append(str(real(*args, **kwargs)))
        return stubs[-1]

    monkeypatch.setattr(engine_module, "TestGenerator", capture)

    # the same label on two conditions whose predicates name the value differently
    @ensures(("value >= 0", lambda value: value >= 0), ("value >= 0", lambda other: other >= 0))
    def f(x):
        return x

    f(-3)
    assert [v["condition"] for v in violations()] == ["value >= 0", "value >= 0"]
    assert "assert result >= 0" in stubs[0]
    assert "assert value >= 0" in stubs[1]


# ---- async functions ----------------------------------------------------------------------------

def test_async_functions_are_checked(strict_mode, violations):
    @ensure_types
    @requires(n=lambda n: n >= 0)
    @ensures(lambda result: result < 100)
    async def square(n: int) -> int:
        await asyncio.sleep(0)
        return n * n

    assert asyncio.iscoroutinefunction(square)
    assert asyncio.run(square(3)) == 9
    assert violations() == []

    assert asyncio.run(square(-1)) is None          # precondition blocks the call
    assert asyncio.run(square(20)) == 400           # postcondition fails
    assert asyncio.run(square(2.5)) == 6.25         # wrong arg type and wrong return type
    assert [v["contract_type"] for v in violations()] == [
        "precondition", "postcondition", "type_checker", "type_checker"]


def test_no_check_on_async(strict_mode, violations):
    @no_check
    @ensure_types
    async def f(x: int) -> int:
        return x

    assert asyncio.run(f("a")) == "a"
    assert violations() == []


# ---- raise_on_violation / configure ------------------------------------------------------------

def test_raise_on_violation_blocks_bad_calls(strict_mode, restore_config):
    configure(raise_on_violation=True)
    calls = []

    @ensure_types
    def f(x: int) -> int:
        calls.append(x)
        return x

    with pytest.raises(ContractViolationError) as excinfo:
        f("a")
    assert calls == []  # the function never ran
    [violation] = excinfo.value.violations
    assert violation.arg_name == "x"
    assert "f('a')" in str(excinfo.value)


def test_raise_on_violation_postcondition(strict_mode, restore_config):
    configure(raise_on_violation=True)

    @ensures(lambda result: result > 0)
    def f():
        return 0

    with pytest.raises(ContractViolationError):
        f()


def test_raise_only_in_strict_mode(warn_mode, restore_config, violations):
    configure(raise_on_violation=True)

    @ensure_types
    def f(x: int) -> int:
        return x

    assert f("a") == "a"
    assert len(violations()) == 2


def test_configure_mode(restore_config, violations):
    configure(mode="off")

    @ensure_types
    def f(x: int) -> int:
        return x

    f("a")
    assert violations() == []
    with pytest.raises(ValueError):
        configure(mode="loud")


# ---- Slack plugin (against a real local HTTP server) -------------------------------------------

def test_slack_notifier_posts_to_webhook():
    from typesafex.contracts.violations import Violation
    from typesafex.plugins.slack_notifier import SlackNotifier

    received = []

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            received.append(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
            self.send_response(200)
            self.end_headers()

        def log_message(self, *args):
            pass

    server = HTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.handle_request)
    thread.start()
    try:
        url = f"http://127.0.0.1:{server.server_port}/hook"
        SlackNotifier(webhook_url=url).on_violation(
            Violation(func="withdraw", reason="Pre-condition failed: amount > 0", location="precondition"))
        thread.join(timeout=5)
    finally:
        server.server_close()
    assert "withdraw" in received[0]["text"]
    assert "amount > 0" in received[0]["text"]


def test_slack_notifier_without_webhook_is_silent(monkeypatch):
    from typesafex.contracts.violations import Violation
    from typesafex.plugins.slack_notifier import WEBHOOK_ENV, SlackNotifier

    monkeypatch.delenv(WEBHOOK_ENV, raising=False)
    SlackNotifier().on_violation(Violation(func="f", reason="r", location="precondition"))


def test_slack_notifier_network_error_is_logged(caplog):
    from typesafex.contracts.violations import Violation
    from typesafex.plugins.slack_notifier import SlackNotifier

    SlackNotifier(webhook_url="http://127.0.0.1:9/nothing", timeout=0.5).on_violation(
        Violation(func="f", reason="r", location="precondition"))
    assert "could not post to Slack" in caplog.text


def test_blocked_call_is_not_reported_as_bad_return(strict_mode, violations):
    @ensure_types
    @ensures(lambda result: result is not None)
    @requires(x=lambda x: x > 0)
    def f(x: int) -> int:
        return x

    assert f(-1) is None
    assert [v["contract_type"] for v in violations()] == ["precondition"]
    assert f(2) == 2
    assert len(violations()) == 1
