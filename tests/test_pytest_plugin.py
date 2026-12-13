import pytest

from typesafex import get_session_violations
from typesafex.core import engine

pytest_plugins = ["pytester"]

TEST_SOURCE = """
from typesafex import ensure_types

@ensure_types
def identity(x: int) -> int:
    return x

def test_bad():
    assert identity("bad") == "bad"
"""


@pytest.mark.parametrize("option, outcome, mode", [
    ("--typesafex", {"failed": 1}, "strict"),
    ("--typesafex=strict", {"failed": 1}, "strict"),
    ("--typesafex=warn", {"passed": 1}, "warn"),
])
def test_pytest_plugin_modes(pytester, option, outcome, mode):
    pytester.makepyfile(TEST_SOURCE)
    result = pytester.runpytest_subprocess("-q", option)
    result.assert_outcomes(**outcome)
    result.stdout.fnmatch_lines([f"*TypeSafeX: * violation(s) ({mode} mode)*", "*type_checker: *"])


def test_without_option_preserves_normal_behavior(pytester):
    pytester.makepyfile(TEST_SOURCE)
    pytester.makeconftest("import sys\nassert 'typesafex' not in sys.modules\n"
                          "import typesafex\ntypesafex.configure(mode='off')")
    result = pytester.runpytest_subprocess("-q")
    result.assert_outcomes(passed=1)
    assert "TypeSafeX:" not in result.stdout.str()


def test_invalid_mode(pytester):
    pytester.makepyfile("def test_ok(): pass")
    result = pytester.runpytest_subprocess("--typesafex=invalid")
    assert result.ret == pytest.ExitCode.USAGE_ERROR


def test_clean_run_summary(pytester):
    pytester.makepyfile("def test_ok(): pass")
    result = pytester.runpytest_subprocess("--typesafex")
    result.assert_outcomes(passed=1)
    result.stdout.fnmatch_lines(["*TypeSafeX: 0 violation(s) (strict mode)*"])


def test_inprocess_cleanup_restores_state(pytester, monkeypatch):
    from typesafex import configure
    from typesafex.core.engine import mode_context

    configure(mode="warn", raise_on_violation=False)
    monkeypatch.setattr(engine, "_session_violations", [{"contract_type": "previous"}])
    original = get_session_violations()
    previous_token = mode_context.set("off")
    try:
        pytester.makepyfile(TEST_SOURCE)
        result = pytester.runpytest_inprocess("--typesafex")
        result.assert_outcomes(failed=1)
        assert engine.CONFIG["mode"] == "warn"
        assert engine.CONFIG["raise_on_violation"] is False
        assert mode_context.get() == "off"
        assert get_session_violations() == original
    finally:
        mode_context.reset(previous_token)
        configure(mode="strict", raise_on_violation=False)
