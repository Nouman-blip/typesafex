"""
JSON report of every violation recorded during a run:

    {
      "tool": "typesafex",
      "generated_at": "2026-12-09T21:30:00",
      "total": 4,
      "by_contract": {"type_checker": 2, "precondition": 1, "postcondition": 1},
      "by_function": {"withdraw": 2, ...},
      "violations": [{"func_name": ..., "contract_type": ..., "reason": ...}, ...]
    }
"""
from __future__ import annotations

import json
import logging
import os
import tempfile
import time
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List, Optional

logger = logging.getLogger("typesafex")


class ViolationJson:
    @staticmethod
    def build(violation_data: List[Dict[str, Any]]) -> Dict[str, Any]:
        return {
            "tool": "typesafex",
            "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
            "total": len(violation_data),
            "by_contract": dict(Counter(v.get("contract_type") for v in violation_data)),
            "by_function": dict(Counter(v.get("func_name") for v in violation_data)),
            "violations": violation_data,
        }

    @staticmethod
    def save_to_file(file_path: Optional[str], violation_data: List[Dict[str, Any]]) -> Path:
        """Write the report atomically (a crash never leaves a half-written file)."""
        if not isinstance(violation_data, list):
            raise ValueError("Violation data must be a list.")
        path = Path(file_path or "violation_report.json")
        path.parent.mkdir(parents=True, exist_ok=True)
        report = ViolationJson.build(violation_data)

        fd, tmp_name = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.", suffix=".tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as tmp:
                json.dump(report, tmp, indent=2, ensure_ascii=False, default=repr)
            os.replace(tmp_name, path)
        except BaseException:
            if os.path.exists(tmp_name):
                os.unlink(tmp_name)
            raise
        logger.debug(f"Violation report saved to {path}")
        return path
