# TypeSafeX

[![CI](https://github.com/Nouman-blip/typesafex/actions/workflows/ci.yml/badge.svg)](https://github.com/Nouman-blip/typesafex/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.10%20%7C%203.11%20%7C%203.12%20%7C%203.13-blue)
![Coverage](https://img.shields.io/badge/coverage-94%25-brightgreen)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)
[![Ruff](https://img.shields.io/badge/lint-ruff-261230)](https://github.com/astral-sh/ruff)

**Runtime contract enforcement for Python.** Type hints and docstrings say what a
function *should* do; TypeSafeX checks that it *actually* does, while your code
runs, and can fail your CI build when it doesn't.

```python
from typesafex import ensure_types, requires, ensures

@ensure_types
@requires(amount=lambda amount: amount > 0)
@ensures(lambda balance: balance >= 0)
def withdraw(balance: int, amount: int) -> int:
    return balance - amount
```

```text
$ typesafex check examples/demo.py --ci
ERROR [typesafex] [type_checker] greet(42): Argument name: expected str, got int (42)
ERROR [typesafex] [type_checker] average({'math': [90, 80.5]}): Argument scores['math'][1]: expected int, got float (80.5) in scores: Dict[str, List[int]]
ERROR [typesafex] [precondition] withdraw(100, -5): Pre-condition failed: amount > 0
ERROR [typesafex] [postcondition] withdraw(10, 50): Post-condition failed: balance >= 0
ERROR [typesafex] [postcondition] fetch_score(42): Post-condition failed: 0 <= result <= 100
TypeSafeX checked examples/demo.py: 5 violation(s) in 'strict' mode.
ERROR [typesafex] ❌ 5 violation(s) found -- build failed.
$ echo $?
1
```

## Features

- **Deep runtime type checking** with `@ensure_types`: `List`, `Dict`, `Set`,
  `Tuple`, `Optional`, `Union`, `X | Y`, `TypeVar`, user generics and string
  annotations, checked recursively. Errors point at the **exact element** that is
  wrong (`scores['math'][1]`), not just "expected dict".
- **Design by contract**: `@requires` (preconditions, which block the call in
  strict mode) and `@ensures` (postconditions). Labels are generated from the lambda
  source, so `lambda amount: amount > 0` is reported as `amount > 0`.
- **Sync and `async` functions** are supported by every decorator.
- **Three modes**: `strict`, `warn` and `off`, plus optional
  `raise_on_violation` to turn violations into `ContractViolationError`.
- **CI gating**: `--ci` / `--fail-on-warn` set the process exit code.
- **Regression-test suggestions**: every violation becomes a ready-to-edit
  pytest stub, optionally written to `tests/generated/`.
- **JSON reports** with totals per function and per contract type, written atomically.
- **Plugin system**: a lifecycle hook API (`on_violation`, `on_pass`,
  `on_test_generated`). Plugins load from a module name or file path and
  are isolated, so a failing plugin never crashes your program. It ships with a
  real Slack webhook notifier.
- **Low overhead**: signatures and type hints are resolved once per function.
  Mode `off` costs about 0.5 µs per call.

## Install

```bash
pip install typesafex
```

or the latest development version:

```bash
pip install git+https://github.com/Nouman-blip/typesafex.git
```

## Usage

### Decorators

```python
import asyncio
from typing import Dict, List, Optional
from typesafex import ensure_types, requires, ensures, no_check

@ensure_types
def average(scores: Dict[str, List[int]]) -> Optional[float]:
    values = [s for group in scores.values() for s in group]
    return sum(values) / len(values) if values else None

# conditions: a callable, a (label, callable) tuple, or a list of them
@requires(name=("name is not empty", bool), amount=[lambda a: a > 0, lambda a: a < 10_000])
def deposit(name: str, amount: int) -> int: ...

@ensure_types
@ensures(lambda result: 0 <= result <= 100)
async def fetch_score(user_id: int) -> int: ...

@no_check            # opt one function out, whatever the decorator order
@ensure_types
def hot_path(x: int) -> int: ...
```

### From code

```python
import typesafex

typesafex.configure(mode="strict", raise_on_violation=True)

try:
    withdraw(100, -5)
except typesafex.ContractViolationError as err:
    print(err.violations[0].reason)   # Pre-condition failed: amount > 0
```

### Command line

```bash
typesafex check app.py                         # strict mode (default)
typesafex check app.py --mode warn             # log warnings, keep running
typesafex check app.py --report                # write reports/violations.json
typesafex check app.py --export-test           # write suggested tests to tests/generated/
typesafex check app.py --ci                    # exit 1 on any violation
typesafex check app.py --mode warn --ci --fail-on-warn
typesafex plugins | typesafex config | typesafex version
```

| mode     | behaviour                                                                                         |
|----------|---------------------------------------------------------------------------------------------------|
| `strict` | log errors, notify plugins, suggest tests; failed preconditions block the call                   |
| `warn`   | log warnings and keep running                                                                     |
| `off`    | skip every check                                                                                  |

### Suggested regression test

```python
def test_withdraw_precondition():
    # TypeSafeX: withdraw(100, -5) -> Pre-condition failed: amount > 0
    result = withdraw(100, -5)
    assert -5 > 0
```

## pytest integration

Install TypeSafeX into the environment where pytest runs. The plugin is
registered automatically but changes no settings unless requested:

```bash
pytest --typesafex
pytest --typesafex=warn
pytest tests/ --typesafex=strict
```

Strict mode raises `ContractViolationError` for broken contracts, so uncaught
violations fail the test. Warn mode records violations without raising; the
application's own exceptions or assertions can still fail a test. Both modes
print a session summary by contract type. Explicit `=strict` is recommended
when putting the option before positional test paths. Prior in-process
configuration is restored at session cleanup. The summary covers records in
the current process that have not been cleared by application code.

## Configuration

`./.typesafex.yaml` (or `~/.typesafex.yaml`) is merged over the built-in
defaults, and command-line options override both.

```yaml
mode: strict                 # strict | warn | off
raise_on_violation: false

plugins:
  enabled: true
  paths:                     # dotted module names or .py files
    - typesafex.plugins.violation_counter
    - typesafex.plugins.test_collector
    # - typesafex.plugins.slack_notifier   # set TYPESAFEX_SLACK_WEBHOOK

test_generation:
  export_test_stub: false
  export_stub_path: tests/generated

reporting:
  export_report: false
  json_file_path: reports/violations.json
```

## Architecture

```mermaid
flowchart LR
    D["Decorators<br/>@ensure_types · @requires · @ensures"] --> W["contract_wrapper<br/>(sync + async)"]
    W --> TC["TypeChecker<br/>recursive type-hint validation"]
    W --> E["Engine<br/>mode · reporting · raise"]
    C["Config<br/>YAML · CLI · configure()"] --> E
    E --> PM["PluginManager"]
    PM --> P1["ViolationCounter"]
    PM --> P2["TestCollector"]
    PM --> P3["SlackNotifier"]
    E --> R["JSON report"]
    E --> T["TestGenerator"]
    CLI["typesafex check"] --> E
```

| package                | responsibility                                                     |
|------------------------|--------------------------------------------------------------------|
| `typesafex.decorators` | public decorators and condition parsing                            |
| `typesafex.contracts`  | `TypeChecker`, `Violation`, `ContractViolationError`               |
| `typesafex.core`       | `Engine` (mode handling), `PluginManager`, sync/async wrapper      |
| `typesafex.reporting`  | JSON reports and regression-test generation                        |
| `typesafex.plugins`    | `PluginBase` and the built-in plugins                              |
| `typesafex.cli`        | Typer command-line interface                                       |

Per-run settings (mode, report, CI flags) live in `contextvars`, so they are
safe to use with threads and asyncio tasks.

## Writing a plugin

```python
# my_plugin.py
from typesafex.plugins.plugin_base import PluginBase

class Metrics(PluginBase):
    def on_violation(self, violation):
        statsd.increment("contract_violation", tags=[violation.location])

Plugin = Metrics
```

Then add `my_plugin.py` to `plugins.paths`.

## Performance

`python benchmarks/overhead.py` (Python 3.13):

| case                                                  | µs / call |
|-------------------------------------------------------|----------:|
| plain function                                        |      0.03 |
| `@ensure_types`                                       |       3.4 |
| `@ensure_types` + `@requires` + `@ensures`            |       8.0 |
| `@ensure_types`, `Dict[str, List[int]]` of 100 ints   |      23.5 |
| `@ensure_types` with mode `off`                       |       0.5 |

Caching each function's signature and resolved hints made type checking about
4.7× faster than the first implementation.

## Development

```bash
pip install -e ".[dev]"
```

```bash
pytest --cov
```

```bash
ruff check .
```

CI runs lint and the test suite on Python 3.10 to 3.13, enforces at least 90%
coverage, and runs the CLI against `examples/demo.py`.

## Contributing

Contributions are welcome! See [CONTRIBUTING.md](CONTRIBUTING.md) to get set up,
and look for issues labelled
[`good first issue`](https://github.com/Nouman-blip/typesafex/labels/good%20first%20issue).

## Roadmap

- `@invariant` for class invariants
- pytest plugin (`pytest --typesafex`) to enforce contracts during test runs
- HTML report
- publish to PyPI

## License

[MIT](LICENSE)
