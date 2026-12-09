"""
TypeSafeX command line interface.

    typesafex check script.py [--mode strict|warn|off] [--report] [--export-test] [--ci] [--fail-on-warn]
                              [--log-level debug|info|warning|error | --quiet]
    typesafex plugins | config | version
"""
from __future__ import annotations

import logging
import runpy
import sys
from pathlib import Path
from typing import Optional

import typer

from typesafex import __version__
from typesafex.config.loader import load_config
from typesafex.core import engine
from typesafex.core.engine import (
    VALID_MODES,
    ci_context,
    compute_exit_code,
    export_test_stub_context,
    fail_on_warn_context,
    get_session_violations,
    mode_context,
    report_context,
    reset_session,
)
from typesafex.core.plugin_manager import PluginManager

LOG_LEVELS = ("debug", "info", "warning", "error")

app = typer.Typer(help="TypeSafeX: runtime contract enforcement for Python.", no_args_is_help=True)


@app.command(help="Run a Python script with its contracts enforced.")
def check(
    target: Path = typer.Argument(..., exists=True, dir_okay=False,
                                  help="Python script to run with contracts enforced."),
    mode_override: Optional[str] = typer.Option(None, "--mode", "-m",
                                                help="Enforcement mode: strict, warn or off."),
    export_test: bool = typer.Option(False, "--export-test", "-e",
                                     help="Write suggested regression tests to files."),
    report: bool = typer.Option(False, "--report", "-r", help="Write a JSON report of violations."),
    ci: bool = typer.Option(False, "--ci", "-c", help="CI mode: exit 1 when violations are found."),
    fail_on_warn: bool = typer.Option(False, "--fail-on-warn", "-f",
                                      help="In CI, treat warnings as a failed build."),
    log_level: Optional[str] = typer.Option(None, "--log-level", "-l",
                                            help="TypeSafeX log level: debug, info, warning or error."),
    quiet: bool = typer.Option(False, "--quiet", "-q",
                               help="Only log violations and warnings (same as --log-level warning): "
                                    "hides the suggested tests."),
) -> None:
    config = engine.CONFIG
    effective_mode = mode_override if mode_override is not None else config["mode"]
    if effective_mode not in VALID_MODES:
        typer.echo(f"Invalid mode '{effective_mode}'. Choose from: {', '.join(VALID_MODES)}", err=True)
        raise typer.Exit(code=2)
    if quiet and log_level is not None:
        typer.echo("Use either --quiet or --log-level, not both.", err=True)
        raise typer.Exit(code=2)
    if quiet:
        log_level = "warning"
    if log_level is not None and log_level.lower() not in LOG_LEVELS:
        typer.echo(f"Invalid log level '{log_level}'. Choose from: {', '.join(LOG_LEVELS)}", err=True)
        raise typer.Exit(code=2)

    # only TypeSafeX's own logger, and only for this run
    logger = logging.getLogger("typesafex")
    old_level = logger.level
    if log_level is not None:
        logger.setLevel(log_level.upper())

    tokens = [
        (mode_context, mode_context.set(effective_mode)),
        (export_test_stub_context, export_test_stub_context.set(
            export_test or bool(config["test_generation"]["export_test_stub"]))),
        (report_context, report_context.set(report or bool(config["reporting"]["export_report"]))),
        (ci_context, ci_context.set(ci)),
        (fail_on_warn_context, fail_on_warn_context.set(fail_on_warn)),
    ]

    reset_session()
    script = target.resolve()
    script_dir = str(script.parent)
    # let the script import modules that sit next to it, and see its own name in argv
    sys.path.insert(0, script_dir)
    old_argv = sys.argv
    sys.argv = [str(script)]
    try:
        runpy.run_path(str(script), run_name="__main__")
        count = len(get_session_violations())
        typer.echo(f"TypeSafeX checked {target}: {count} violation(s) in '{effective_mode}' mode.")
        exit_code = compute_exit_code(effective_mode, ci, fail_on_warn)
    finally:
        logger.setLevel(old_level)
        sys.argv = old_argv
        if script_dir in sys.path:
            sys.path.remove(script_dir)
        for var, token in reversed(tokens):
            var.reset(token)
    raise typer.Exit(code=exit_code)


@app.command(help="List the loaded plugins.")
def plugins() -> None:
    try:
        for plugin in PluginManager(load_config()).plugins:
            typer.echo(type(plugin).__name__)
    except Exception as e:  # noqa: BLE001
        typer.echo(f"Error listing plugins: {e}", err=True)
        raise typer.Exit(code=1)


@app.command(help="Show the effective configuration.")
def config() -> None:
    typer.echo("Current configuration settings:")
    for key, value in load_config().items():
        typer.echo(f"{key}: {value}")


@app.command(help="Show the TypeSafeX version.")
def version() -> None:
    typer.echo(f"TypeSafeX {__version__}")


if __name__ == "__main__":
    app()
