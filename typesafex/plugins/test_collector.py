"""
Plugin: TestCollector

Collects the regression-test suggestions TypeSafeX makes in strict mode.
With ``--export-test`` (or ``test_generation.export_test_stub: true``) they are
written to ``test_generation.export_stub_path``, one file per function/contract,
without duplicating a stub that is already there.
"""
from __future__ import annotations

import logging
from pathlib import Path
from typing import Optional

from typesafex.config.loader import load_config
from typesafex.plugins.plugin_base import PluginBase

logger = logging.getLogger("typesafex")

FILE_HEADER = (
    "# Regression tests suggested by TypeSafeX.\n"
    "# Import the function under test, then turn each suggestion into a real test.\n"
    "# Type mismatch tests require strict mode and raise_on_violation=True.\n"
)


class TestCollector(PluginBase):
    __test__ = False  # not a pytest test class

    def __init__(self, export_path: Optional[str] = None) -> None:
        self.test_stub_config = export_path or load_config()["test_generation"]["export_stub_path"]

    def on_test_generated(self, func_name: str, location: str, export_test: bool, test_stub: str) -> None:
        if not test_stub:
            raise ValueError("Test stub is empty. Nothing to export.")
        if not export_test:
            logger.info(f"[TEST-SUGGESTION]{test_stub}")
            return

        folder_path = Path(self.test_stub_config)
        full_file_path = folder_path / f"test_{func_name}_{location}.py"
        try:
            folder_path.mkdir(parents=True, exist_ok=True)
            content = full_file_path.read_text(encoding="utf-8") if full_file_path.exists() else FILE_HEADER
            if test_stub in content:
                return
            full_file_path.write_text(content + test_stub, encoding="utf-8")
        except OSError as e:
            logger.warning(f"[TEST-SUGGESTION] could not write {full_file_path}: {e}")
            return
        logger.info(f"[TEST-SUGGESTION] saved to {full_file_path}")


# make it dynamically loadable
Plugin = TestCollector
