from typesafex.contracts.violations import Violation


class PluginBase:
    """
    Base class for TypeSafeX plugins. Override any hook you need.

    A plugin module must expose its class as ``Plugin``:

        class MyPlugin(PluginBase):
            def on_violation(self, violation): ...

        Plugin = MyPlugin
    """

    def on_violation(self, violation: Violation) -> None:
        """called for every contract violation (strict and warn mode)"""

    def on_pass(self, function_name: str) -> None:
        """called when a checked call had no violation"""

    def on_test_generated(self, func_name: str, location: str, export_test: bool, test_stub: str) -> None:
        """called in strict mode with a suggested regression test"""
