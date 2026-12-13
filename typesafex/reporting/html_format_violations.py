"""Standalone HTML report of the violations recorded during a run."""
from __future__ import annotations

import os
import tempfile
from html import escape
from pathlib import Path
from typing import Any, Dict, List

from typesafex.reporting.json_format_violations import ViolationJson


def _text(value: Any) -> str:
    return escape(str(value), quote=True)


def _summary(counts: Dict[str, int]) -> str:
    return "<ul>" + "".join(
        f"<li>{_text(name)}: {_text(count)}</li>" for name, count in counts.items()
    ) + "</ul>"


class ViolationHtml:
    @staticmethod
    def render(violation_data: List[Dict[str, Any]]) -> str:
        """Build a self-contained report; all record values are plain escaped text."""
        report = ViolationJson.build(violation_data)
        fields = ("func_name", "contract_type", "reason", "condition", "arg_name",
                  "arg_val", "args", "kwargs", "mode", "timestamp")
        rows = "".join(
            "<tr>" + "".join(f"<td>{_text(record.get(field, ''))}</td>" for field in fields) + "</tr>"
            for record in report["violations"]
        )
        if rows:
            headers = "".join(f"<th scope='col'>{_text(field)}</th>" for field in fields)
            details = f"<div class='scroll'><table><thead><tr>{headers}</tr></thead><tbody>{rows}</tbody></table></div>"
        else:
            details = "<p>No violations recorded.</p>"
        return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'">
<title>TypeSafeX violation report</title>
<style>
body {{ font: 16px system-ui, sans-serif; margin: 2rem; color: #222; background: #fff; }}
.scroll {{ overflow-x: auto; }}
table {{ border-collapse: collapse; width: 100%; }}
th, td {{ border: 1px solid #ccc; padding: .5rem; text-align: left; vertical-align: top;
          white-space: pre-wrap; overflow-wrap: anywhere; }}
th {{ background: #eee; }}
</style>
</head>
<body>
<h1>TypeSafeX violation report</h1>
<p>Generated: {_text(report["generated_at"])}</p>
<p>Total violations: {_text(report["total"])}</p>
<h2>By function</h2>
{_summary(report["by_function"])}
<h2>By contract type</h2>
{_summary(report["by_contract"])}
<h2>Violations</h2>
{details}
</body>
</html>
"""

    @staticmethod
    def save_to_file(file_path: Path, violation_data: List[Dict[str, Any]]) -> Path:
        """Replace the report atomically using a temporary file in its directory."""
        path = Path(file_path)
        content = ViolationHtml.render(violation_data)
        path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp_name = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.", suffix=".tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as tmp:
                tmp.write(content)
            os.replace(tmp_name, path)
        finally:
            if os.path.exists(tmp_name):
                os.unlink(tmp_name)
        return path
