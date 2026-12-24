"""업무 규칙을 처리합니다. 화면 입출력은 하지 않습니다."""

import heapq
from dataclasses import asdict
from pathlib import Path

from budget_app import validators
from budget_app.errors import BudgetError
from budget_app.models import Transaction, TransactionDraft
from budget_app.repositories import CategoryStore, TransactionRepository


class CategoryService:
    """카테고리 추가, 조회, 삭제 규칙."""

    def __init__(self, data_dir: Path) -> None:
        self.categories = CategoryStore(data_dir)
        self.transactions = TransactionRepository(data_dir)

    def list_names(self) -> list[str]:
        return sorted(self.categories.load())

    def add(self, name: str) -> str:
        name = validators.parse_category_name(name)
        names = self.categories.load()
        if name in names:
            raise BudgetError(
                f"이미 있는 카테고리입니다: {name}",
                "category list 로 확인하세요.",
            )
        self.categories.save([*names, name])
        return name

    def remove(self, name: str) -> str:
        name = validators.parse_category_name(name)
        names = self.categories.load()
        if name not in names:
            raise BudgetError(
                f"없는 카테고리입니다: {name}",
                "category list 로 확인하세요.",
            )
        used = sum(1 for t in self.transactions.iter_all() if t.category == name)
        if used:
            raise BudgetError(
                f"사용 중인 카테고리는 삭제할 수 없습니다: {name} (거래 {used}건)",
                f"search -category {name} 로 확인한 뒤 update 로 카테고리를 바꾸세요.",
            )
        self.categories.save(n for n in names if n != name)
        return name


def newest_key(transaction: Transaction) -> tuple[str, int]:
    """최신순 기준: 날짜, 같은 날은 id 번호."""
    return transaction.date, int(transaction.id.removeprefix("TX-"))


class BudgetService:
    """거래 추가와 조회 규칙."""

    def __init__(self, data_dir: Path) -> None:
        self.categories = CategoryStore(data_dir)
        self.transactions = TransactionRepository(data_dir)

    def category_names(self) -> list[str]:
        return sorted(self.categories.load())

    def add(self, draft: TransactionDraft) -> Transaction:
        validators.parse_registered_category(draft.category, self.categories.load())
        transaction = Transaction(id=self.transactions.next_id(), **asdict(draft))
        self.transactions.append(transaction)
        return transaction

    def latest(self, limit: int) -> list[Transaction]:
        # 파일 전체가 아니라 가장 최신 limit건만 메모리에 남습니다.
        return heapq.nlargest(limit, self.transactions.iter_all(), key=newest_key)