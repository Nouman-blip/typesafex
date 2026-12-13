"""Opt-in pytest integration for runtime contract enforcement."""
from collections import Counter

from typesafex import configure, get_session_violations, reset_session
from typesafex.core import engine


def pytest_addoption(parser):
    group = parser.getgroup("typesafex")
    group.addoption(
        "--typesafex", nargs="?", const="strict", default=None,
        choices=("strict", "warn"),
        help="Enforce TypeSafeX contracts in strict (default) or warn mode.",
    )


def pytest_configure(config):
    mode = config.getoption("typesafex")
    if mode is None:
        return

    previous_mode = engine.CONFIG["mode"]
    previous_raise = engine.CONFIG["raise_on_violation"]
    previous_manager = engine._shared_plugin_manager
    previous_violations = get_session_violations()
    token = engine.mode_context.set(mode)

    def restore():
        engine.mode_context.reset(token)
        configure(mode=previous_mode, raise_on_violation=previous_raise)
        engine._shared_plugin_manager = previous_manager
        engine._session_violations[:] = previous_violations

    config.add_cleanup(restore)
    configure(mode=mode, raise_on_violation=mode == "strict")
    reset_session()


def pytest_terminal_summary(terminalreporter, config):
    mode = config.getoption("typesafex")
    if mode is None:
        return
    violations = get_session_violations()
    terminalreporter.write_sep("-", f"TypeSafeX: {len(violations)} violation(s) ({mode} mode)")
    counts = Counter(record.get("contract_type", "unknown") for record in violations)
    for contract, count in sorted(counts.items()):
        terminalreporter.write_line(f"{contract}: {count}")
