# TypeSafeX: runtime contract enforcement tool for Python

TypeSafeX checks your functions while they run:

- **type checker** – `@ensure_types` checks arguments and return values against
  their type hints (`int`, `List[int]`, `Dict[str, List[int]]`, `Optional`,
  `Union`, `X | None`, `Tuple`, `Set`, `TypeVar`, custom generics, ...)
- **pre conditions** – `@requires` checks arguments before the function runs
- **post conditions** – `@ensures` checks the return value
- **`@no_check`** – switches all checks off for one function

Every violation can be logged, sent to plugins, written to a JSON report and
turned into a suggested test.

## Install

```bash
pip install .
```

## Usage

```python
from typing import Dict, List
from decorators.ensure_types import ensure_types
from decorators.requires import requires
from decorators.ensures import ensures
from decorators.no_check import no_check


@ensure_types
def average(scores: Dict[str, List[int]]) -> float:
    values = [s for group in scores.values() for s in group]
    return sum(values) / len(values)


@requires({"amount": [("amount > 0", lambda amount: amount > 0)]})
@ensures(("balance >= 0", lambda balance: balance >= 0))
def withdraw(balance: int, amount: int) -> int:
    return balance - amount


@no_check
@ensure_types
def trusted(x: int) -> int:
    return x
```

- `@requires` takes a dict `{argument_name: [(label, predicate), ...]}`.
- `@ensures` takes `(label, predicate)` tuples; the predicate gets the return value.

Run a script with contracts enforced:

```bash
typesafex check examples/demo.py
```

### Modes

| mode     | what happens                                                                    |
|----------|---------------------------------------------------------------------------------|
| `strict` | log every violation as an error, call plugins, suggest tests; a failed `@requires` blocks the call |
| `warn`   | ⚠️ log a warning and keep running                                               |
| `off`    | check nothing                                                                   |

```bash
typesafex check examples/demo.py --mode warn
```

### Options

```bash
typesafex check examples/demo.py --export-test      # write suggested tests to tests/generated/
typesafex check examples/demo.py --report           # write reports/violations.json
typesafex check examples/demo.py --ci               # exit 1 if strict mode found violations
typesafex check examples/demo.py --mode warn --ci --fail-on-warn   # exit 1 on warnings too
```

Other commands: `typesafex plugins`, `typesafex config`, `typesafex version`.

## Configuration

Settings are read from `./.typesafex.yaml`, then `~/.typesafex.yaml`, and fall
back to built-in defaults. Command-line options override the file.

```yaml
mode: strict            # strict | warn | off

plugins:
  enabled: true
  paths:
    - plugins/slack_notifier.py
    - plugins/test_collector.py
    - plugins/violation_counter.py

test_generation:
  export_test_stub: false
  export_stub_path: tests/generated

reporting:
  export_report: false
  json_file_path: reports/violations.json
```

## Plugins

A plugin is a Python file that defines a class named `Plugin` that inherits from
`PluginBase` and overrides any of these hooks:

```python
from plugins.plugin_base import PluginBase

class MyPlugin(PluginBase):
    def on_violation(self, violation): ...
    def on_pass(self, function_name): ...
    def on_test_generated(self, func_name, location, export_test, test_stub): ...

Plugin = MyPlugin
```

An error inside a plugin is printed and never stops your program.

## Development

```bash
pip install -e ".[dev]"
```

```bash
pytest
```
