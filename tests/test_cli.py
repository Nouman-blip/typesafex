from pathlib import Path

from typer.testing import CliRunner

from typesafex.cli.main import app

runner = CliRunner()
DEMO = str(Path(__file__).resolve().parents[1] / "examples" / "demo.py")


def test_check_strict_without_ci_exits_zero():
    result = runner.invoke(app, ["check", DEMO])
    assert result.exit_code == 0, result.output
    assert "5 violation(s) in 'strict' mode" in result.output


def test_check_ci_fails_on_violations():
    assert runner.invoke(app, ["check", DEMO, "--ci"]).exit_code == 1


def test_check_warn_ci_passes_unless_fail_on_warn():
    assert runner.invoke(app, ["check", DEMO, "--mode", "warn", "--ci"]).exit_code == 0
    assert runner.invoke(app, ["check", DEMO, "--mode", "warn", "--ci", "--fail-on-warn"]).exit_code == 1


def test_check_off_mode():
    result = runner.invoke(app, ["check", DEMO, "--mode", "off", "--ci"])
    assert result.exit_code == 0
    assert "0 violation(s)" in result.output


def test_check_clean_script_passes_ci(tmp_path):
    script = tmp_path / "clean.py"
    script.write_text(
        "from typesafex.decorators.ensure_types import ensure_types\n"
        "@ensure_types\n"
        "def f(x: int) -> int:\n"
        "    return x\n"
        "f(1)\n"
    )
    assert runner.invoke(app, ["check", str(script), "--ci"]).exit_code == 0


def test_invalid_mode_is_rejected():
    result = runner.invoke(app, ["check", DEMO, "--mode", "loud"])
    assert result.exit_code == 2


def test_missing_file_is_rejected(tmp_path):
    assert runner.invoke(app, ["check", str(tmp_path / "nope.py")]).exit_code != 0


def test_other_commands():
    assert runner.invoke(app, ["version"]).exit_code == 0
    assert "ViolationCounter" in runner.invoke(app, ["plugins"]).output
    assert "mode" in runner.invoke(app, ["config"]).output
