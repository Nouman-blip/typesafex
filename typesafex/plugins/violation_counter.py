from collections import Counter

from typesafex.contracts.violations import Violation
from typesafex.plugins.plugin_base import PluginBase


class ViolationCounter(PluginBase):
    """Counts violations, in total and per function."""

    def __init__(self) -> None:
        self.counted_violation = 0
        self.per_function: Counter = Counter()

    def on_violation(self, violation: Violation) -> None:
        if violation:
            self.counted_violation += 1
            self.per_function[violation.func] += 1


# make it dynamically loadable
Plugin = ViolationCounter
