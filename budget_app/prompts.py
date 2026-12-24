"""대화형 입력을 담당합니다."""

import sys
from collections.abc import Callable
from typing import TypeVar

from budget_app.errors import ValidationError

T = TypeVar("T")


def ask(label: str, parse: Callable[[str], T]) -> T:
    """올바른 값이 들어올 때까지 같은 항목을 다시 묻습니다."""
    while True:
        try:
            return parse(input(label))
        except ValidationError as error:
            print(f"[오류] {error.message}", file=sys.stderr)
            print(f"[힌트] {error.hint}", file=sys.stderr)