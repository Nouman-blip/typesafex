"""
PluginManager: the bridge between the TypeSafeX engine and the plugins that
extend its behaviour.

* imports/loads plugins, either from a ``.py`` file path or a dotted module name
* validates them (the module must expose a ``Plugin`` class deriving from PluginBase)
* stores the plugin instances in ``self.plugins``
* dispatches lifecycle events (``on_violation``, ``on_pass``, ``on_test_generated``)
"""
from __future__ import annotations

import importlib
import importlib.util
import logging
from pathlib import Path
from types import ModuleType
from typing import Any, Iterable, List

from typesafex.plugins.plugin_base import PluginBase

logger = logging.getLogger("typesafex")

# folder that holds the typesafex package, so paths such as
# "plugins/violation_counter.py" also resolve to the built-in plugins
PACKAGE_ROOT = Path(__file__).resolve().parents[1]


class PluginManager:
    def __init__(self, config: dict) -> None:
        plugin_config = config.get("plugins", {})
        enabled = plugin_config.get("enabled", True)
        if isinstance(enabled, str):
            enabled = enabled.strip().lower() not in ("false", "0", "no", "off")
        self.plugins: List[PluginBase] = (
            self._load_plugins(plugin_config.get("paths", [])) if enabled else []
        )

    def _load_plugins(self, paths: Iterable[str]) -> List[PluginBase]:
        loaded = []
        for path in paths:
            plugin = self._import_plugin(path)
            if not isinstance(plugin, PluginBase):
                raise TypeError(f"[PLUGIN ERROR] Plugin '{path}' must inherit from PluginBase.")
            loaded.append(plugin)
        return loaded

    def _import_plugin(self, path: str) -> PluginBase:
        module = self._import_module(path)
        plugin_class = getattr(module, "Plugin", None)
        if plugin_class is None:
            raise ValueError(f"[PLUGIN ERROR] Plugin '{path}' must define a class named 'Plugin'.")
        return plugin_class()

    @classmethod
    def _import_module(cls, path: str) -> ModuleType:
        """import a plugin from a .py file or from a dotted module name"""
        if not str(path).endswith(".py"):
            return importlib.import_module(path)
        resolved = cls._resolve_path(path)
        spec = importlib.util.spec_from_file_location(Path(resolved).stem, resolved)
        if spec is None or spec.loader is None:
            raise ImportError(f"Could not load plugin from {path}")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module

    @staticmethod
    def _resolve_path(path: str) -> str:
        """
        paths are relative to the current directory; fall back to the
        TypeSafeX install folder for the built-in plugins
        """
        candidate = Path(path)
        if candidate.exists() or candidate.is_absolute():
            return str(candidate)
        builtin = PACKAGE_ROOT / candidate
        return str(builtin) if builtin.exists() else str(candidate)

    def dispatch(self, hook_name: str, *args: Any) -> None:
        """call a hook on every plugin; a failing plugin never stops the program"""
        for plugin in self.plugins:
            method = getattr(plugin, hook_name, None)
            if callable(method):
                try:
                    method(*args)
                except Exception as e:  # noqa: BLE001 - plugins must never crash the host
                    logger.warning(f"[PLUGIN ERROR] {type(plugin).__name__}.{hook_name}: {e}")
