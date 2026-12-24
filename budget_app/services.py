"""업무 규칙을 처리합니다. 화면 입출력은 하지 않습니다."""

import calendar
import heapq
from collections.abc import Iterable, Iterator
from dataclasses import asdict, replace
from itertools import chain
from pathlib import Path

from budget_app import csv_io, validators
from budget_app.errors import BudgetError, ValidationError
from budget_app.models import (
    Budget,
    ImportResult,
    MonthlySummary,
    RecurringRule,
    SearchFilter,
    Transaction,
    TransactionChanges,
    TransactionDraft,
)
from budget_app.repositories import (
    DATA_FILES,
    BudgetStore,
    CategoryStore,
    IdSequence,
    RecurringStore,
    TransactionRepository,
)


class CategoryService:
    """카테고리 추가, 조회, 삭제 규칙."""

    def __init__(self, data_dir: Path) -> None:
        self.categories = CategoryStore(data_dir)
        self.transactions = TransactionRepository(data_dir)
        self.recurring = RecurringStore(data_dir)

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
        rules = sum(1 for r in self.recurring.load() if r.category == name)
        if used or rules:
            raise BudgetError(
                f"사용 중인 카테고리는 삭제할 수 없습니다: {name} "
                f"(거래 {used}건, 반복 내역 {rules}건)",
                "거래는 update 로 바꾸고, 반복 내역은 recurring remove 로 지우세요.",
            )
        self.categories.save(n for n in names if n != name)
        return name


def newest_key(transaction: Transaction) -> tuple[str, int]:
    """최신순 기준: 날짜, 같은 날은 id 번호."""
    return transaction.date, int(transaction.id.removeprefix("TX-"))


class BudgetService:
    """거래 추가와 조회 규칙."""

    def __init__(self, data_dir: Path) -> None:
        self.data_dir = data_dir
        self.categories = CategoryStore(data_dir)
        self.transactions = TransactionRepository(data_dir)
        self.budgets = BudgetStore(data_dir)

    def import_csv(self, path: Path) -> ImportResult:
        categories = self.categories.load()
        drafts: list[TransactionDraft] = []
        skipped: list[tuple[int, str]] = []
        for line_number, row in csv_io.read_rows(path):
            try:
                drafts.append(parse_row(row, categories))
            except ValidationError as error:
                skipped.append((line_number, error.message))

        if drafts:
            ids = self.transactions.next_ids(len(drafts))
            added = [
                Transaction(id=new_id, **asdict(draft))
                for new_id, draft in zip(ids, drafts)
            ]
            # 기존 + 새 거래를 임시 파일에 쓰고 한 번에 교체합니다.
            self.transactions.replace_all(chain(self.transactions.iter_all(), added))
        return ImportResult(len(drafts), skipped)

    def export_csv(
        self, path: Path, condition: SearchFilter, month: str | None = None
    ) -> int:
        protected = [self.data_dir / name for name in (*DATA_FILES, "app.log")]
        if path.exists() and any(p.exists() and path.samefile(p) for p in protected):
            raise BudgetError(
                f"저장 파일에는 내보낼 수 없습니다: {path}",
                "다른 파일 이름을 지정하세요. 예: export.csv",
            )
        matched = filter_transactions(self.transactions.iter_all(), condition)
        if month is not None:
            matched = (t for t in matched if t.date.startswith(f"{month}-"))
        return csv_io.write_transactions(path, matched)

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


def parse_row(row: dict[str, str], categories: list[str]) -> TransactionDraft:
    """CSV 한 행을 검증해 입력값으로 만듭니다."""
    return TransactionDraft(
        date=validators.parse_date(row["date"]),
        type=validators.parse_type(row["type"]),
        category=validators.parse_registered_category(row["category"], categories),
        amount=validators.parse_amount(row["amount"]),
        memo=validators.normalize_memo(row["memo"]),
        tags=validators.parse_tags(row["tags"]),
    )


class RecurringService:
    """반복 내역 등록과 월별 자동 생성 규칙."""

    def __init__(self, data_dir: Path) -> None:
        self.rules = RecurringStore(data_dir)
        self.categories = CategoryStore(data_dir)
        self.transactions = TransactionRepository(data_dir)
        self.sequence = IdSequence(data_dir)

    def category_names(self) -> list[str]:
        return sorted(self.categories.load())

    def list_rules(self) -> list[RecurringRule]:
        return self.rules.load()

    def add(self, rule: RecurringRule) -> RecurringRule:
        validators.parse_registered_category(rule.category, self.categories.load())
        rules = self.rules.load()
        largest = max((int(r.id.removeprefix("RC-")) for r in rules), default=0)
        number = self.sequence.next_number("recurring", largest)
        saved = replace(rule, id=f"RC-{number:04d}")
        self.rules.save([*rules, saved])
        return saved

    def remove(self, rule_id: str) -> None:
        rules = self.rules.load()
        remaining = [r for r in rules if r.id != rule_id]
        if len(remaining) == len(rules):
            raise BudgetError(
                f"없는 데이터입니다: {rule_id}", "recurring list 로 id를 확인하세요."
            )
        self.rules.save(remaining)

    def run(self, month: str) -> tuple[int, int]:
        """그달의 거래를 만들고 (생성 건수, 건너뛴 건수)를 반환합니다."""
        year, month_number = map(int, month.split("-"))
        last_day = calendar.monthrange(year, month_number)[1]
        made = {
            t.source
            for t in self.transactions.iter_all()
            if t.source and t.source.endswith(f":{month}")
        }
        rules = self.rules.load()
        pending = [r for r in rules if f"{r.id}:{month}" not in made]

        if pending:
            ids = self.transactions.next_ids(len(pending))
            added = [
                Transaction(
                    id=new_id,
                    type=r.type,
                    date=f"{month}-{min(r.day, last_day):02d}",
                    amount=r.amount,
                    category=r.category,
                    memo=r.memo,
                    tags=list(r.tags),
                    source=f"{r.id}:{month}",
                )
                for new_id, r in zip(ids, pending)
            ]
            # 임시 파일에 쓰고 교체하므로 전부 반영되거나 전혀 반영되지 않습니다.
            self.transactions.replace_all(chain(self.transactions.iter_all(), added))
        return len(pending), len(rules) - len(pending)