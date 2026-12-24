"""대화형 입력을 담당합니다."""

import sys
from collections.abc import Callable
from typing import TypeVar

from budget_app import validators
from budget_app.errors import ValidationError
from budget_app.models import RecurringRule, TransactionDraft

T = TypeVar("T")


def ask(label: str, parse: Callable[[str], T]) -> T:
    """올바른 값이 들어올 때까지 같은 항목을 다시 묻습니다."""
    while True:
        try:
            return parse(input(label))
        except ValidationError as error:
            print(f"[오류] {error.message}", file=sys.stderr)
            print(f"[힌트] {error.hint}", file=sys.stderr)


def _category_parser(categories: list[str]) -> Callable[[str], str]:
    def parse(text: str) -> str:
        try:
            return validators.parse_registered_category(text, categories)
        except ValidationError as error:
            raise ValidationError(
                error.message,
                f"등록된 카테고리: {', '.join(categories)} "
                "(새 이름은 category add 로 먼저 등록)",
            ) from None

    return parse


def _ask_memo_and_tags() -> tuple[str, list[str]]:
    memo = validators.normalize_memo(input("메모(선택): "))
    tags = validators.parse_tags(input("태그(쉼표로 구분, 없으면 엔터): "))
    return memo, tags


def ask_transaction(categories: list[str]) -> TransactionDraft:
    """거래 항목을 순서대로 입력받습니다."""
    date = ask("날짜(YYYY-MM-DD): ", validators.parse_date)
    transaction_type = ask("타입(income/expense): ", validators.parse_type)
    category = ask("카테고리: ", _category_parser(categories))
    amount = ask("금액(양수): ", validators.parse_amount)
    memo, tags = _ask_memo_and_tags()
    return TransactionDraft(transaction_type, date, amount, category, memo, tags)


def ask_recurring(categories: list[str]) -> RecurringRule:
    """반복 규칙을 입력받습니다. id는 저장할 때 정해집니다."""
    transaction_type = ask("타입(income/expense): ", validators.parse_type)
    category = ask("카테고리: ", _category_parser(categories))
    amount = ask("금액(양수): ", validators.parse_amount)
    day = ask("매월 며칠(1~31): ", validators.parse_day)
    memo, tags = _ask_memo_and_tags()
    return RecurringRule("", transaction_type, category, amount, day, memo, tags)