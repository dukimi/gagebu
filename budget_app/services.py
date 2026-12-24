"""업무 규칙을 처리합니다. 화면 입출력은 하지 않습니다."""

import heapq
from collections.abc import Iterable, Iterator
from dataclasses import asdict, replace
from pathlib import Path

from budget_app import validators
from budget_app.errors import BudgetError
from budget_app.models import (
    Budget,
    MonthlySummary,
    SearchFilter,
    Transaction,
    TransactionChanges,
    TransactionDraft,
)
from budget_app.repositories import (
    BudgetStore,
    CategoryStore,
    TransactionRepository,
)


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
        self.budgets = BudgetStore(data_dir)
    def set_budget(self, month: str, amount: int) -> Budget:
        budget = Budget(month, amount)
        others = [b for b in self.budgets.load() if b.month != month]
        self.budgets.save([*others, budget])
        return budget

    def list_budgets(self) -> list[Budget]:
        return sorted(self.budgets.load(), key=lambda b: b.month, reverse=True)

    def summarize(self, month: str, top: int) -> MonthlySummary:
        count = income = expense = 0
        by_category: dict[str, int] = {}
        # 파일을 한 번만 읽으며 모든 합계를 누적합니다.
        for t in self.transactions.iter_all():
            if not t.date.startswith(f"{month}-"):
                continue
            count += 1
            if t.type == "income":
                income += t.amount
            else:
                expense += t.amount
                by_category[t.category] = by_category.get(t.category, 0) + t.amount

        # 금액 내림차순, 같으면 이름순
        ranked = sorted(by_category.items(), key=lambda item: (-item[1], item[0]))
        budget = next(
            (b.amount for b in self.budgets.load() if b.month == month), None
        )
        return MonthlySummary(month, count, income, expense, ranked[:top], budget)
    
    def category_names(self) -> list[str]:
        return sorted(self.categories.load())

    def add(self, draft: TransactionDraft) -> Transaction:
        validators.parse_registered_category(draft.category, self.categories.load())
        transaction = Transaction(id=self.transactions.next_id(), **asdict(draft))
        self.transactions.append(transaction)
        return transaction
    def get(self, transaction_id: str) -> Transaction:
        for transaction in self.transactions.iter_all():
            if transaction.id == transaction_id:
                return transaction
        raise BudgetError(
            f"없는 데이터입니다: {transaction_id}",
            "list 또는 search 로 id를 확인하세요.",
        )

    def update(self, transaction_id: str, changes: TransactionChanges) -> Transaction:
        if changes.category is not None:
            validators.parse_registered_category(
                changes.category, self.categories.load()
            )
        # 없는 id면 여기서 끝나므로 파일을 건드리지 않습니다.
        current = self.get(transaction_id)
        values = {k: v for k, v in asdict(changes).items() if v is not None}
        updated = replace(current, **values)
        self.transactions.replace_all(
            updated if t.id == transaction_id else t
            for t in self.transactions.iter_all()
        )
        return updated

    def delete(self, transaction_id: str) -> None:
        self.get(transaction_id)
        self.transactions.replace_all(
            t for t in self.transactions.iter_all() if t.id != transaction_id
        )
    
    def latest(self, limit: int) -> list[Transaction]:
        # 파일 전체가 아니라 가장 최신 limit건만 메모리에 남습니다.
        return heapq.nlargest(limit, self.transactions.iter_all(), key=newest_key)
    
    def search(
        self, condition: SearchFilter, limit: int | None = None
    ) -> list[Transaction]:
        # 읽기 -> 필터 -> 정렬. 조건에 맞는 거래만 메모리에 남습니다.
        matched = filter_transactions(self.transactions.iter_all(), condition)
        if limit is None:
            return sorted(matched, key=newest_key, reverse=True)
        return heapq.nlargest(limit, matched, key=newest_key)


def filter_transactions(
    transactions: Iterable[Transaction], condition: SearchFilter
) -> Iterator[Transaction]:
    """모든 조건(AND)에 맞는 거래만 하나씩 내보냅니다."""
    for t in transactions:
        if condition.date_from and t.date < condition.date_from:
            continue
        if condition.date_to and t.date > condition.date_to:
            continue
        if condition.category and t.category != condition.category:
            continue
        if condition.type and t.type != condition.type:
            continue
        if condition.keyword and condition.keyword.casefold() not in t.memo.casefold():
            continue
        if condition.tag and condition.tag not in t.tags:
            continue
        yield t