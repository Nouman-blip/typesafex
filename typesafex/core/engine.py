"""
The TypeSafeX engine: decides what happens to a violation.

Every decorator hands its violations to ``Engine.handle_violations``. Depending
on the mode it logs them, notifies plugins, suggests tests, writes the JSON
report and (optionally) raises ``ContractViolationError``.
"""
from __future__ import annotations

import contextvars
import logging
import time
from typing import Any, Dict, List, Optional, Sequence

from typesafex.config.loader import load_config
from typesafex.contracts.violations import ContractViolationError, Violation
from typesafex.core.plugin_manager import PluginManager
from typesafex.reporting.json_format_violations import ViolationJson
from typesafex.reporting.test_generator import TestGenerator

logger = logging.getLogger("typesafex")
# configure only TypeSafeX's own logger so importing it never changes the
# logging setup of the application being checked
if not logger.handlers:
    _handler = logging.StreamHandler()
    _handler.setFormatter(logging.Formatter("%(levelname)s [typesafex] %(message)s"))
    logger.addHandler(_handler)
    logger.setLevel(logging.INFO)
    logger.propagate = False

CONFIG: Dict[str, Any] = load_config()
VALID_MODES = ("strict", "warn", "off")

report_context: contextvars.ContextVar[bool] = contextvars.ContextVar("report", default=False)
mode_context: contextvars.ContextVar[Optional[str]] = contextvars.ContextVar("mode", default=None)
export_test_stub_context: contextvars.ContextVar[bool] = contextvars.ContextVar("export_test_stub", default=False)
ci_context: contextvars.ContextVar[bool] = contextvars.ContextVar("ci", default=False)
fail_on_warn_context: contextvars.ContextVar[bool] = contextvars.ContextVar("fail_on_warn", default=False)

# attribute set by @no_check on a function to switch its contract checks off
NO_CHECK_ATTR = "__typesafex_no_check__"

# every violation recorded during this run (shared by all Engine instances)
_session_violations: List[Dict[str, Any]] = []
# plugins are loaded once per run, so stateful plugins (e.g. counters) keep state
_shared_plugin_manager: Optional[PluginManager] = None


def configure(mode: Optional[str] = None, raise_on_violation: Optional[bool] = None,
              report: Optional[bool] = None) -> None:
    """
    Configure TypeSafeX from code (the CLI and .typesafex.yaml do the same).

        import typesafex
        typesafex.configure(mode="strict", raise_on_violation=True)
    """
    global _shared_plugin_manager
    if mode is not None:
        if mode not in VALID_MODES:
            raise ValueError(f"mode must be one of {VALID_MODES}, got {mode!r}")
        CONFIG["mode"] = mode
    if raise_on_violation is not None:
        CONFIG["raise_on_violation"] = bool(raise_on_violation)
    if report is not None:
        CONFIG.setdefault("reporting", {})["export_report"] = bool(report)
    _shared_plugin_manager = None


def is_check_disabled(func: Any) -> bool:
    """True if the function was marked with @no_check."""
    return bool(getattr(func, NO_CHECK_ATTR, False))


def get_session_violations() -> List[Dict[str, Any]]:
    """All violations recorded so far in this run."""
    return list(_session_violations)


def reset_session() -> None:
    """Forget every recorded violation (used between runs and in tests)."""
    _session_violations.clear()


def current_mode() -> str:
    return mode_context.get() or CONFIG.get("mode", "strict")


def compute_exit_code(mode: Optional[str] = None, ci: Optional[bool] = None,
                      fail_on_warn: Optional[bool] = None) -> int:
    """
    Decide the process exit code once the checked code has finished running.
    Only CI mode can fail the build:
      * strict mode fails on any violation
      * warn mode fails only with --fail-on-warn
    """
    mode = mode if mode is not None else current_mode()
    ci = ci if ci is not None else ci_context.get()
    fail_on_warn = fail_on_warn if fail_on_warn is not None else fail_on_warn_context.get()
    count = len(_session_violations)

    if not ci:
        return 0
    if mode == "strict" and count:
        logger.error(f"❌ {count} violation(s) found -- build failed.")
        return 1
    if mode == "warn" and fail_on_warn and count:
        logger.error(f"❌ {count} warning(s) found -- build failed (--fail-on-warn).")
        return 1
    logger.info(f"✅ CI passed ({mode} mode).")
    return 0


class Engine:
    """Handles the violations of one checked call according to the current settings."""

    def __init__(self) -> None:
        self._mode: str = current_mode()
        self._report: bool = report_context.get() or bool(CONFIG.get("reporting", {}).get("export_report", False))
        self._export_test_stub: bool = export_test_stub_context.get()
        self._raise: bool = bool(CONFIG.get("raise_on_violation", False))
        # violations handled by this engine instance
        self._violations: List[Dict[str, Any]] = []

    @property
    def mode(self) -> str:
        return self._mode

    @property
    def enabled(self) -> bool:
        return self._mode != "off"

    @property
    def plugin_manager(self) -> PluginManager:
        """Lazy initialization of the plugin manager (shared across the run)."""
        global _shared_plugin_manager
        if _shared_plugin_manager is None:
            _shared_plugin_manager = PluginManager(CONFIG)
        return _shared_plugin_manager

    def handle_violations(self, function_name: str, violations: Sequence[Optional[Violation]]) -> None:
        """
        Handle the violations of one call based on the current mode.

        Raises ContractViolationError in strict mode when ``raise_on_violation`` is on.
        """
        if self._mode == "off":
            return
        if self._mode not in VALID_MODES:
            logger.warning(f"Unknown mode '{self._mode}'. Please choose from: {', '.join(VALID_MODES)}")
            return

        real = [v for v in violations if v]
        if not real:
            self.plugin_manager.dispatch("on_pass", function_name)
            return

        for violation in real:
            record = violation.to_dict()
            record.update(mode=self._mode, timestamp=time.strftime("%Y-%m-%d %H:%M:%S", time.localtime()))
            self._violations.append(record)
            _session_violations.append(record)

            # let plugins (counter, slack, ...) see violations in both modes
            self.plugin_manager.dispatch("on_violation", violation)

            if self._mode == "strict":
                logger.error(str(violation))
                test_stub = TestGenerator(
                    func_name=violation.func,
                    arg_name=violation.arg_name,
                    arg_val=violation.arg_val,
                    location=violation.location,
                    condition=violation.condition,
                    args=violation.args,
                    kwargs=violation.kwargs,
                    reason=violation.reason,
                    value_name=getattr(violation, "value_name", None),
                )
                self.plugin_manager.dispatch("on_test_generated", violation.func, violation.location,
                                             self._export_test_stub, str(test_stub))
            else:  # warn
                logger.warning(str(violation))

        # save every violation seen so far in this run to the JSON report
        if self._report:
            file_path = CONFIG.get("reporting", {}).get("json_file_path")
            ViolationJson.save_to_file(file_path, _session_violations)

        if self._raise and self._mode == "strict":
            raise ContractViolationError(real)
