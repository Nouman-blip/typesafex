"""Lightweight pytest entry point; do not import TypeSafeX until requested."""


def pytest_addoption(parser):
    group = parser.getgroup("typesafex")
    group.addoption(
        "--typesafex", nargs="?", const="strict", default=None,
        choices=("strict", "warn"),
        help="Enforce TypeSafeX contracts in strict (default) or warn mode.",
    )


def pytest_configure(config):
    if config.getoption("typesafex") is not None:
        from typesafex.pytest_plugin import pytest_configure as configure

        configure(config)


def pytest_terminal_summary(terminalreporter, config):
    if config.getoption("typesafex") is not None:
        from typesafex.pytest_plugin import pytest_terminal_summary as summarize

        summarize(terminalreporter, config)
