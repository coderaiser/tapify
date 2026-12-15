from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any


def default_validations() -> dict[str, bool]:
    return {
        "check_duplicates": True,
        "check_scopes": True,
        "check_assertions_count": True,
    }


@dataclass(slots=True)
class TestCase:
    message: str
    fn: Callable[..., Any]
    skip: bool = False
    only: bool = False
    extensions: dict = field(default_factory=dict)
    at: str = ""
    validations: dict = field(default_factory=default_validations)
    timeout: int | None = None
