from config.loader import load_config
from core.plugin_manager import PluginManager
from core.engine import (mode_context, export_test_stub_context, report_context, ci_context,
                         fail_on_warn_context, compute_exit_code, reset_session,
                         get_session_violations, VALID_MODES)
from pathlib import Path
from typing import Optional
import runpy
import sys
import typer

# main entry point for cli
app=typer.Typer(help="TypeSafeX CLI tool. Use 'typesafex --help' subcommands.")
 
# load the config 
CONFIG= load_config()


@app.command(help="Check contracts in your code.")
def check(
         target: Path = typer.Argument(
            ...,
            exists=True,
            dir_okay=False,
            help="Python script to run with contracts enforced.",
         ),
         mode_override: Optional[str] = typer.Option(
            None,  #defualt value
            "--mode",  # long form of the option
            "-m",  #optional short term
            help=f"Override enforecement mode for this check.  ",
         ),
         export_test: Optional[bool] = typer.Option(
                False,  # default value
                "--export-test",  # long form of the option
                "-e",  # optional short term
                help="Export test stubs to a file.",
            ),
        report: Optional[bool] = typer.Option(
            False,  # default value
            "--report",  # long form of the option
            "-r",  # optional short term
            help="Generate a json report of violations.",
        ),
        ci: Optional[bool] = typer.Option(
            False,  # default value
            "--ci",  # long form of the option
            "-c",  # optional short term
            help="Enable CI mode(failed on violation).",
        ),
        fail_on_warn: Optional[bool] = typer.Option(
            False,  # default value
            "--fail-on-warn",  # long form of the option
            "-f",  # optional short term
            help="Treat warning as build failure.",
        )
        )->None:
    """
    Scans,activate, and optionally enforce runtime contracts on decoratored 
     Python code

     like e.g typesafex check script.py
       or typesafex check script.py --mode warn
    
    """
    effective_mode = mode_override if mode_override is not None else CONFIG['mode']
    if effective_mode not in VALID_MODES:
        typer.echo(f"Invalid mode '{effective_mode}'. Choose from: {', '.join(VALID_MODES)}", err=True)
        raise typer.Exit(code=2)
    mode_token = mode_context.set(effective_mode)
    # Set the export_test context variable based on the command line option
    effective_export_test= export_test or bool(CONFIG['test_generation']['export_test_stub'])
    export_test_token = export_test_stub_context.set(effective_export_test)
    # Set the report context variable based on the command line option
    effective_report = report or bool(CONFIG['reporting']['export_report'])
    report_token = report_context.set(effective_report)
    # Set the CI context variable based on the command line option
    ci_token = ci_context.set(bool(ci))
    # Set the fail_on_warn context variable based on the command line option
    fail_on_warn_token = fail_on_warn_context.set(bool(fail_on_warn))

    reset_session()
    script = target.resolve()
    # let the script import modules that sit next to it
    sys.path.insert(0, str(script.parent))
    try:
        runpy.run_path(str(script), run_name="__main__")
        violations = get_session_violations()
        typer.echo(f"[TYPESAFEX] Checked {target}: {len(violations)} violation(s) in '{effective_mode}' mode.")
        exit_code = compute_exit_code(effective_mode, bool(ci), bool(fail_on_warn))
    finally:
        sys.path.remove(str(script.parent))
        mode_context.reset(mode_token)
        export_test_stub_context.reset(export_test_token)
        report_context.reset(report_token)
        ci_context.reset(ci_token)
        fail_on_warn_context.reset(fail_on_warn_token)
    raise typer.Exit(code=exit_code)


@app.command(help="List all loaded plugins.")
def plugins():
    try:
        # Initialize the PluginManager with the loaded config
        plugin_manager = PluginManager(CONFIG)
        for plugin in plugin_manager.plugins:
            typer.echo(f"{plugin.__class__.__name__}")
    except Exception as e:
        typer.echo(f"Error listing plugins: {e}", err=True)

@app.command(help="List all configuration settings.")
def config():
    """
    List all configuration settings.
    """
    typer.echo("Current configuration settings:")
    for key, value in CONFIG.items():
        typer.echo(f"{key}: {value}")

@app.command(help="Run the TypeSafeX CLI version command.")
def version():
    """
    Get the TypeSafeX CLI version.
    """
    typer.echo(f"TypeSafeX CLI version is '0.1.0' .")

if __name__ == "__main__":
    app()