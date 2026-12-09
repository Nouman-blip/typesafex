import json

import pytest

import typesafex.core.engine as engine_module
from typesafex.contracts.violations import Violation
from typesafex.core.engine import Engine, ci_context, compute_exit_code, mode_context, report_context, reset_session
from typesafex.core.plugin_manager import PluginManager


def make_violation(**overrides):
    data = dict(func="f", reason="bad", location="type_checker", arg_name="x",
                arg_val=1, condition="type mismatch", args=(1,), kwargs={})
    data.update(overrides)
    return Violation(**data)


class TestEngine:
    """
    main core engine part of the integeration tests
    """
    def test_plugin_manager_is_lazy_and_shared(self, strict_mode):
        first, second = Engine(), Engine()
        assert isinstance(first.plugin_manager, PluginManager)
        assert first.plugin_manager is second.plugin_manager

    def test_mode_defaults_to_config(self):
        assert Engine()._mode == engine_module.CONFIG["mode"]

    def test_strict_records_every_violation(self, strict_mode, violations):
        Engine().handle_violations("f", [make_violation(arg_name="a"), make_violation(arg_name="b")])
        assert [v["arg_name"] for v in violations()] == ["a", "b"]
        assert all(v["mode"] == "strict" for v in violations())

    def test_empty_entries_are_skipped_not_fatal(self, strict_mode, violations):
        Engine().handle_violations("f", [None, make_violation()])
        assert len(violations()) == 1

    def test_off_mode_ignores(self, off_mode, violations):
        Engine().handle_violations("f", [make_violation()])
        assert violations() == []

    def test_unknown_mode_is_ignored(self, violations):
        token = mode_context.set("loud")
        try:
            Engine().handle_violations("f", [make_violation()])
        finally:
            mode_context.reset(token)
        assert violations() == []

    def test_does_not_exit_in_ci_mode(self, strict_mode):
        token = ci_context.set(True)
        try:
            # used to call sys.exit() here and kill the user's program
            Engine().handle_violations("f", [make_violation()])
            Engine().handle_violations("f", [])
        finally:
            ci_context.reset(token)

    def test_plugins_receive_violations(self, strict_mode):
        engine = Engine()
        counter = next(p for p in engine.plugin_manager.plugins
                       if type(p).__name__ == "ViolationCounter")
        engine.handle_violations("f", [make_violation(), make_violation()])
        assert counter.counted_violation == 2

    def test_report_contains_all_violations_of_the_run(self, strict_mode, tmp_path, monkeypatch):
        report_file = tmp_path / "out" / "violations.json"
        monkeypatch.setitem(engine_module.CONFIG["reporting"], "json_file_path", str(report_file))
        token = report_context.set(True)
        try:
            Engine().handle_violations("f", [make_violation(arg_name="a", args=(object(),))])
            Engine().handle_violations("g", [make_violation(func="g", arg_name="b")])
        finally:
            report_context.reset(token)
        data = json.loads(report_file.read_text())
        assert data["total"] == 2
        assert data["by_function"] == {"f": 1, "g": 1}
        assert [d["func_name"] for d in data["violations"]] == ["f", "g"]


@pytest.mark.parametrize("mode, ci, fail_on_warn, found, code", [
    ("strict", False, False, 2, 0),
    ("strict", True, False, 0, 0),
    ("strict", True, False, 2, 1),
    ("warn", True, False, 2, 0),
    ("warn", True, True, 2, 1),
    ("warn", True, True, 0, 0),
    ("off", True, True, 0, 0),
])
def test_compute_exit_code(mode, ci, fail_on_warn, found, code):
    reset_session()
    engine_module._session_violations.extend({"n": i} for i in range(found))
    assert compute_exit_code(mode, ci, fail_on_warn) == code
