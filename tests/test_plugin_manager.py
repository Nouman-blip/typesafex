import pytest

from typesafex.config.loader import load_config
from typesafex.core.plugin_manager import PluginManager
from typesafex.plugins.plugin_base import PluginBase


def test_loads_configured_plugins():
    manager = PluginManager(load_config())
    names = {type(p).__name__ for p in manager.plugins}
    assert {"TestCollector", "ViolationCounter"} <= names
    assert all(isinstance(p, PluginBase) for p in manager.plugins)


def test_plugin_without_plugin_class_is_rejected(tmp_path):
    bad = tmp_path / "bad_plugin.py"
    bad.write_text("x = 1\n")
    with pytest.raises(ValueError, match="must define a class named 'Plugin'"):
        PluginManager({"plugins": {"paths": [str(bad)]}})


def test_dispatch_calls_hooks_and_survives_plugin_errors(tmp_path, caplog):
    plugin = tmp_path / "custom.py"
    plugin.write_text(
        "from typesafex.plugins.plugin_base import PluginBase\n"
        "seen = []\n"
        "class Plugin(PluginBase):\n"
        "    def on_pass(self, name):\n"
        "        seen.append(name)\n"
        "        raise RuntimeError('boom')\n"
    )
    manager = PluginManager({"plugins": {"paths": [str(plugin)]}})
    manager.dispatch("on_pass", "f")
    manager.dispatch("hook_that_does_not_exist", "f")
    assert "[PLUGIN ERROR]" in caplog.text


def test_test_collector_writes_stub_once(tmp_path):
    from typesafex.plugins.test_collector import TestCollector

    collector = TestCollector()
    collector.test_stub_config = str(tmp_path)
    stub = "\ndef test_f_precondition():\n   assert True\n"
    collector.on_test_generated("f", "precondition", True, stub)
    collector.on_test_generated("f", "precondition", True, stub)
    written = (tmp_path / "test_f_precondition.py").read_text()
    assert written.count("def test_f_precondition") == 1


def test_builtin_plugins_load_from_any_directory(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    manager = PluginManager(load_config())
    assert len(manager.plugins) == 2


def test_plugins_can_be_disabled():
    assert PluginManager({"plugins": {"enabled": False, "paths": ["plugins/slack_notifier.py"]}}).plugins == []
