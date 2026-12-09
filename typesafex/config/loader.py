"""
Configuration loading.

Settings come from the first file found in CONFIG_PATHS (the project's
``.typesafex.yaml``, then ``~/.typesafex.yaml``), merged over DEFAULT_CONFIG so
a partial file is enough. Without any file TypeSafeX still works on defaults.
"""
from __future__ import annotations

import copy
import os
from typing import Any, Dict

import yaml

DEFAULT_CONFIG: Dict[str, Any] = {
    "mode": "strict",  # strict | warn | off
    "raise_on_violation": False,  # strict mode: raise ContractViolationError
    "plugins": {
        "enabled": True,
        "paths": [
            "typesafex.plugins.violation_counter",
            "typesafex.plugins.test_collector",
        ],
    },
    "test_generation": {
        "export_test_stub": False,
        "export_stub_path": "tests/generated",
    },
    "reporting": {
        "export_report": False,
        "json_file_path": "reports/violations.json",
    },
}

CONFIG_PATHS = [
    "./.typesafex.yaml",
    os.path.expanduser("~/.typesafex.yaml"),
]


def load_config() -> Dict[str, Any]:
    """Load ./.typesafex.yaml (or ~/.typesafex.yaml) merged over the defaults."""
    for path in CONFIG_PATHS:
        if os.path.exists(path):
            with open(path, encoding="utf-8") as f:
                user_config = yaml.safe_load(f) or {}
            if not isinstance(user_config, dict):
                raise ValueError(f"{path}: the configuration must be a mapping")
            return merge_dicts(DEFAULT_CONFIG, user_config)
    return copy.deepcopy(DEFAULT_CONFIG)


def merge_dicts(default: Dict[str, Any], override: Dict[str, Any]) -> Dict[str, Any]:
    """Recursively merge two dicts (useful when the user overrides part of the config)."""
    merged = copy.deepcopy(default)
    for key, value in override.items():
        if key in merged and isinstance(merged[key], dict) and isinstance(value, dict):
            merged[key] = merge_dicts(merged[key], value)
        else:
            merged[key] = value
    return merged
