# Changelog

## Unreleased

### Added
- Release workflow that publishes to PyPI on each GitHub Release (trusted publishing).
- CONTRIBUTING guide, code of conduct, issue and pull request templates.

### Fixed
- Recursively validate reusable sequence, set and mapping ABCs, including mismatch locations; iterator checks remain non-consuming.

## 0.2.0

### Added
- Public API: `from typesafex import ensure_types, requires, ensures, no_check, configure`.
- `async def` support for every decorator.
- Short condition syntax: `@requires(amount=lambda amount: amount > 0)`, `@ensures(lambda r: r >= 0)`,
  with labels generated from the lambda source.
- `raise_on_violation` option and `ContractViolationError`.
- `configure()` to set the mode from code.
- Error messages point at the exact wrong element (`scores['math'][1]: expected int, got float`).
- String annotations (`from __future__ import annotations`) are resolved.
- `typesafex check <script.py>` runs any script with contracts enforced.
- Plugins can be loaded by dotted module name; the Slack notifier posts to a real webhook.
- JSON report summary (totals per function and per contract type), written atomically.
- GitHub Actions CI (ruff, pytest on Python 3.10–3.13, coverage ≥ 90%), benchmark script, MIT license.

### Changed
- Code moved into a single `typesafex` package.
- `@ensure_types` checks arguments before the call, so bad input is reported even if the function crashes.
- In warn mode a failed precondition no longer blocks the call.
- About 4.7× lower overhead by caching signatures and type hints per function.

### Fixed
- `List[X]`, `Tuple[X, ...]`, `Set[X]` checks crashed or were wrong; `Dict[K, V]` always passed.
- False "return type" violations for functions without a return annotation, or whose call was blocked.
- `@ensures` crashed when a postcondition failed; `@no_check` did nothing.
- The engine stopped at the first empty entry and called `exit()` in the middle of the program.
- Importing TypeSafeX no longer turns on DEBUG logging globally.

## 0.1.0
- First version: `@ensure_types`, `@requires`, `@ensures`, modes, plugins, JSON report, test stubs, CLI.
