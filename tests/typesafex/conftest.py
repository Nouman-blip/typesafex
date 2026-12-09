"""
Shared fixtures for the TypeSafeX test-suite.

flow:
-- a decorated function runs
-- the decorator hands its violations to the Engine
-- the Engine reads the mode/report/ci settings from context vars
-- violations are recorded for the whole run (get_session_violations)
"""
from pathlib import Path
import pytest

import core.engine as engine_module
from core.engine import mode_context, report_context, export_test_stub_context, reset_session

REPO_ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture(autouse=True)
def clean_session(monkeypatch):
    """Run every test from the repo root (plugin paths are relative) with a fresh session."""
    monkeypatch.chdir(REPO_ROOT)
    reset_session()
    monkeypatch.setattr(engine_module, "_shared_plugin_manager", None)
    yield
    reset_session()


def _set(var, value):
    token = var.set(value)
    return lambda: var.reset(token)


@pytest.fixture
def strict_mode():
    undo = _set(mode_context, "strict")
    yield
    undo()


@pytest.fixture
def warn_mode():
    undo = _set(mode_context, "warn")
    yield
    undo()


@pytest.fixture
def off_mode():
    undo = _set(mode_context, "off")
    yield
    undo()


@pytest.fixture
def violations():
    """Return a callable giving the violations recorded so far."""
    return engine_module.get_session_violations
