from pathlib import Path

import pytest
from typer.testing import CliRunner

from typesafex.cli.main import app
from typesafex.core import engine

runner = CliRunner()
DEMO = str(Path(__file__).resolve().parents[1] / "examples" / "demo.py")


@pytest.mark.parametrize("mode, extra, expected_exit, total", [
    ("strict", ["--ci"], 1, 5),
    ("warn", ["--ci"], 0, 5),
    ("warn", ["--ci", "--fail-on-warn"], 1, 5),
    ("off", ["--ci"], 0, 0),
])
def test_cli_html_report(tmp_path, mode, extra, expected_exit, total):
    path = tmp_path / "nested" / "report.html"
    result = runner.invoke(app, ["check", DEMO, "--mode", mode, "--report-html", str(path), *extra])
    assert result.exit_code == expected_exit, result.output
    content = path.read_text(encoding="utf-8")
    assert f"Total violations: {total}" in content
    assert "<!doctype html>" in content
    assert "By function" in content
    assert "By contract type" in content


def test_cli_html_and_json_coexist(tmp_path, monkeypatch):
    json_path = tmp_path / "report.json"
    html_path = tmp_path / "report.html"
    monkeypatch.setitem(engine.CONFIG["reporting"], "json_file_path", str(json_path))
    result = runner.invoke(app, ["check", DEMO, "--report", "--report-html", str(html_path)])
    assert result.exit_code == 0, result.output
    assert json_path.is_file()
    assert html_path.is_file()


def test_report_escapes_every_dynamic_field(tmp_path):
    from typesafex.reporting.html_format_violations import ViolationHtml

    payload = "<script>alert('x')</script>&"
    record = dict.fromkeys(("func_name", "contract_type", "reason", "condition", "arg_name",
                            "arg_val", "args", "kwargs", "mode", "timestamp"), payload)
    path = ViolationHtml.save_to_file(tmp_path / "report.html", [record])
    content = path.read_text(encoding="utf-8")
    assert "<script>" not in content
    assert payload not in content
    assert "&lt;script&gt;" in content
    assert "&amp;" in content
    assert "&#x27;" in content
    assert "Total violations: 1" in content


def test_report_empty_and_replaces_existing(tmp_path):
    from typesafex.reporting.html_format_violations import ViolationHtml

    path = tmp_path / "report.html"
    path.write_text("old contents", encoding="utf-8")
    assert ViolationHtml.save_to_file(path, []) == path
    assert "No violations recorded." in path.read_text(encoding="utf-8")
    assert "old contents" not in path.read_text(encoding="utf-8")


def test_atomic_write_failure_preserves_existing(tmp_path, monkeypatch):
    from typesafex.reporting import html_format_violations as html_report

    path = tmp_path / "report.html"
    path.write_text("original", encoding="utf-8")

    def fail_replace(*args):
        raise OSError("simulated write failure")

    monkeypatch.setattr(html_report.os, "replace", fail_replace)
    with pytest.raises(OSError, match="simulated write failure"):
        html_report.ViolationHtml.save_to_file(path, [])
    assert path.read_text(encoding="utf-8") == "original"
    assert list(tmp_path.iterdir()) == [path]


def test_report_written_when_contract_raises(tmp_path, monkeypatch):
    monkeypatch.setitem(engine.CONFIG, "raise_on_violation", True)
    path = tmp_path / "report.html"
    result = runner.invoke(app, ["check", DEMO, "--mode", "strict", "--report-html", str(path)])
    assert result.exit_code != 0
    assert "Total violations:" in path.read_text(encoding="utf-8")
