from config.loader import load_config
from reporting.test_generator import TestGenerator
from reporting.json_format_violations import ViolationJson
from core.plugin_manager import PluginManager
from typing import List, Dict, Any, Optional
import contextvars
import logging
import time

logger = logging.getLogger('typesafex')
# configure only TypeSafeX's own logger so importing it never changes the
# logging setup of the application being checked
if not logger.handlers:
    _handler = logging.StreamHandler()
    _handler.setFormatter(logging.Formatter("%(levelname)s:%(name)s:%(message)s"))
    logger.addHandler(_handler)
    logger.setLevel(logging.INFO)
    logger.propagate = False

# load config from config.loader
CONFIG = load_config()
VALID_MODES = ("strict", "warn", "off")

report_context = contextvars.ContextVar("report", default=False)
mode_context = contextvars.ContextVar("mode", default=None)
export_test_stub_context = contextvars.ContextVar("export_test_stub", default=False)
ci_context = contextvars.ContextVar("ci", default=False)
fail_on_warn_context = contextvars.ContextVar("fail_on_warn", default=False)

# attribute set by @no_check on a function to switch its contract checks off
NO_CHECK_ATTR = "__typesafex_no_check__"

# every violation recorded during this run (shared by all Engine instances)
_session_violations: List[Dict[str, Any]] = []
# plugins are loaded once per run, so stateful plugins (e.g. counters) keep state
_shared_plugin_manager: Optional[PluginManager] = None


def is_check_disabled(func) -> bool:
    """True if the function was marked with @no_check."""
    return getattr(func, NO_CHECK_ATTR, False)


def get_session_violations() -> List[Dict[str, Any]]:
    """All violations recorded so far in this run."""
    return list(_session_violations)


def reset_session() -> None:
    """Forget every recorded violation (used between runs and in tests)."""
    _session_violations.clear()


def compute_exit_code(mode: Optional[str] = None, ci: Optional[bool] = None,
                      fail_on_warn: Optional[bool] = None) -> int:
    """
    Decide the process exit code once the checked code has finished running.
    Only CI mode can fail the build:
      * strict mode fails on any violation
      * warn mode fails only with --fail-on-warn
    """
    mode = mode if mode is not None else (mode_context.get() or CONFIG.get("mode", "strict"))
    ci = ci if ci is not None else ci_context.get()
    fail_on_warn = fail_on_warn if fail_on_warn is not None else fail_on_warn_context.get()
    count = len(_session_violations)

    if not ci:
        return 0
    if mode == "strict" and count:
        logger.error(f"[TYPESAFEX] ❌ {count} violation(s) found -- build failed.")
        return 1
    if mode == "warn" and fail_on_warn and count:
        logger.error(f"[TYPESAFEX] ❌ {count} warning(s) found -- build failed (--fail-on-warn).")
        return 1
    logger.info(f"[TYPESAFEX] ✅ CI mode passed with mode == {mode}")
    return 0


class Engine:
    """
    log the function it decides what should print and why
    """
    def __init__(self) -> None:
        self._mode: str = mode_context.get() or CONFIG.get("mode", "strict")
        self._report: bool = report_context.get()
        self._export_test_stub: bool = export_test_stub_context.get()
        self._ci: bool = ci_context.get()
        self._fail_on_warn: bool = fail_on_warn_context.get()
        # violations handled by this engine instance
        self._violations: List[Dict[str, Any]] = []

    @property
    def plugin_manager(self) -> PluginManager:
        """
        Lazy initialization of plugin manager (shared across the run)
        """
        global _shared_plugin_manager
        if _shared_plugin_manager is None:
            _shared_plugin_manager = PluginManager(CONFIG)
        return _shared_plugin_manager

    def handle_violations(self, function_name: str, violations: list) -> None:
        """
        Handle function contract type violations based on the current mode. 
        Args:
          function_name: str of function name to check condition violation
          violations: list of condition's violation
        
        return:
            None: logs the violation
        """
        if self._mode == "off":
            return
        if self._mode not in VALID_MODES:
            logger.warning(f"Unknown mode '{self._mode}'. Please choose from: {', '.join(VALID_MODES)}")
            return

        handled = 0
        for violation in violations:
            if not violation:
                continue
            handled += 1
            record = {
                "func_name": violation.func,
                "reason": violation.reason,
                "arg_name": violation.arg_name,
                "args": violation.args,
                "kwargs": violation.kwargs,
                "contract_type": violation.location,
                "mode": self._mode,
                "timestamp": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime())
            }
            self._violations.append(record)
            _session_violations.append(record)

            # let plugins (counter, slack, ...) see violations in both modes
            self.plugin_manager.dispatch('on_violation', violation)

            if self._mode == 'strict':
                logger.error(str(violation))
                # generate a test stub suggestion
                test_stub = TestGenerator(
                    func_name=violation.func,
                    arg_name=violation.arg_name,
                    arg_val=violation.arg_val,
                    location=violation.location,
                    condition=violation.condition
                )
                self.plugin_manager.dispatch("on_test_generated", violation.func, violation.location,
                                             self._export_test_stub, str(test_stub))
            else:  # warn
                logger.warning(f"[Warn] {violation.reason} (in {violation.func}) -- continuing.")

        if not handled:
            self.plugin_manager.dispatch('on_pass', function_name)
            return

        # save every violation seen so far in this run to the JSON report
        if self._report:
            file_path = CONFIG.get('reporting', {}).get('json_file_path', None)
            ViolationJson.save_to_file(file_path, _session_violations)
            logger.debug(f"Violation data saved to {file_path}")
