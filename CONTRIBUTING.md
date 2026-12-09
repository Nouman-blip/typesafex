# Contributing to TypeSafeX

Thanks for your interest! Bug reports, ideas, docs and code are all welcome.

## Where to start

- Browse issues labelled [`good first issue`](https://github.com/Nouman-blip/typesafex/labels/good%20first%20issue).
- Comment on an issue before you start, so two people don't work on the same thing.
- For a larger change, open an issue first to agree on the approach.

## Set up

```bash
git clone https://github.com/<your-username>/typesafex.git
cd typesafex
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
```

## Before you open a pull request

```bash
pytest --cov
```

```bash
ruff check .
```

CI runs both on Python 3.10–3.13 and requires at least 90% coverage.

Please:

- add tests for every bug fix and feature (a bug fix should come with a test that failed before it)
- keep pull requests focused on one change
- update `README.md` and `CHANGELOG.md` (under an "Unreleased" heading) when behaviour changes
- write clear commit messages, e.g. `fix: Dict key types were not checked`

## Project layout

| path                   | what lives there                                        |
|------------------------|---------------------------------------------------------|
| `typesafex/decorators` | public decorators and condition parsing                 |
| `typesafex/contracts`  | type checker, `Violation`, `ContractViolationError`     |
| `typesafex/core`       | engine (mode handling), plugin manager, sync/async wrapper |
| `typesafex/reporting`  | JSON report, test-stub generation                       |
| `typesafex/plugins`    | plugin base class and built-in plugins                  |
| `typesafex/cli`        | `typesafex` command line                                |
| `tests/`               | pytest suite                                            |
| `benchmarks/`          | performance measurements                                |

## Releasing (maintainers)

1. Bump `__version__` in `typesafex/__init__.py` and update `CHANGELOG.md`.
2. Create a GitHub Release with the tag `vX.Y.Z`. The release workflow publishes it to PyPI.

## Code of conduct

This project follows the [Contributor Covenant](CODE_OF_CONDUCT.md). By taking part you agree to uphold it.
