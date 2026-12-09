"""String annotations (PEP 563) are resolved before checking."""
from __future__ import annotations

from typing import Dict, List

from typesafex import ensure_types


class Account:
    pass


@ensure_types
def open_account(owner: str, tags: Dict[str, List[int]]) -> Account:
    return Account()


@ensure_types
def broken() -> Account:
    return "not an account"


def test_string_annotations_are_resolved(strict_mode, violations):
    open_account("ana", {"a": [1]})
    assert violations() == []
    open_account("ana", {"a": ["x"]})
    broken()
    assert [v["arg_name"] for v in violations()] == ["tags", "return"]
