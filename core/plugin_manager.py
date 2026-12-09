from plugins.plugin_base import PluginBase
import importlib.util
from pathlib import Path
from typing import Any

# folder that holds TypeSafeX's own packages (so built-in plugin paths such as
# "plugins/slack_notifier.py" work from any working directory)
PACKAGE_ROOT = Path(__file__).resolve().parents[1]

class PluginManager:
    """
    PluginManager: This class
                            * import/loads the user defined plugins.
                            * validates them(confirm plugin inherit from PluginBase).
                            * stores them(store all plugin instances in a list self.plugins ).
                            * Dispatches events (on_violation,on_test_generated) on them.
                    Its the bridge between core engine of TypeSafeX and the external plugins 
                    that extend behavior.
    """

    def __init__(self,config) -> None:
        """
        load_config and initialize plugins
        """
        plugin_config = config.get("plugins", {})
        enabled = plugin_config.get("enabled", True)
        if isinstance(enabled, str):
            enabled = enabled.strip().lower() not in ("false", "0", "no", "off")
        self.plugins = self._load_plugins(plugin_config.get("paths", [])) if enabled else []

    def _load_plugins(self,paths:list)->list:
        """
        import plugins from file system
        """
        loaded = []
        for path in paths:
            plugin = self._import_plugins(path)
            if isinstance(plugin, PluginBase):
                loaded.append(plugin)
        return loaded

    def _import_plugins(self, path: str)-> PluginBase:
        """
        import plugin from a given path 
        """
        path = self._resolve_path(path)
        module_name = Path(path).stem
        # Create a module spec and load the module
        spec = importlib.util.spec_from_file_location(module_name, path)
        if spec is None:
            raise ImportError(f"Could not load plugin from {path}")
        plugin_module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(plugin_module)
        plugin_class = getattr(plugin_module, 'Plugin', None)
        if plugin_class is None:
            raise ValueError(f"[PLUGIN ERROR] Plugin '{path}' must define a class named 'Plugin'.")
        plugin_instance = plugin_class()
        return plugin_instance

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

    def dispatch(self,hook_name:str, *args:Any)->None:
        """
        call hook method on each plugin
        """
        for plugin in self.plugins:
            #get the 
            method = getattr(plugin, hook_name, None)
            if callable(method):
                try:
                    method(*args)
                except Exception as e:
                    print(f"[PLUGIN ERROR] {plugin}: {e}")