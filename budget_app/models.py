"""데이터 구조를 정의합니다."""

from dataclasses import asdict, dataclass, field
from typing import Any, Literal

TransactionType = Literal["income", "expense"]


@dataclass(frozen=True)
class Transaction:
    """거래 한 건."""

    id: str
    type: TransactionType
    date: str
    amount: int
    category: str
    memo: str = ""
    tags: list[str] = field(default_factory=list)
    source: str | None = None

    def to_dict(self) -> dict[str, Any]:
        """저장할 수 있는 dict로 바꿉니다."""
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Transaction":
        """저장된 dict를 Transaction으로 되돌립니다."""
        return cls(
            id=data["id"],
            type=data["type"],
            date=data["date"],
            amount=data["amount"],
            category=data["category"],
            memo=data.get("memo", ""),
            tags=list(data.get("tags", [])),
            source=data.get("source"),
        )


@dataclass(frozen=True)
class TransactionDraft:
    """아직 id가 없는 입력값."""

    type: TransactionType
    date: str
    amount: int
    category: str
    memo: str = ""
    tags: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class SearchFilter:
    """검색 조건. None인 항목은 검사하지 않습니다."""

    date_from: str | None = None
    date_to: str | None = None
    category: str | None = None
    type: TransactionType | None = None
    keyword: str | None = None
    tag: str | None = None


@dataclass(frozen=True)
class TransactionChanges:
    """수정할 값. None은 '바꾸지 않음'이고, 빈 값은 '비움'입니다."""

    date: str | None = None
    type: TransactionType | None = None
    category: str | None = None
    amount: int | None = None
    memo: str | None = None
    tags: list[str] | None = None


@dataclass(frozen=True)
class Budget:
    """한 달의 예산."""

    month: str
    amount: int


@dataclass(frozen=True)
class MonthlySummary:
    """월별 요약 결과."""

    month: str
    count: int
    total_income: int
    total_expense: int
    top_categories: list[tuple[str, int]]
    budget: int | None = None

    @property
    def balance(self) -> int:
        return self.total_income - self.total_expense

    @property
    def usage_rate(self) -> float | None:
        if self.budget is None:
            return None
        return self.total_expense / self.budget * 100

    @property
    def over_amount(self) -> int:
        """예산을 넘은 금액. 넘지 않았으면 0."""
        if self.budget is None:
            return 0
        return max(self.total_expense - self.budget, 0)

@dataclass(frozen=True)
class ImportResult:
    """가져오기 결과."""

    imported: int
    skipped: list[tuple[int, str]]


@dataclass(frozen=True)
class RecurringRule:
    """매월 반복되는 거래 규칙."""

    id: str
    type: TransactionType
    category: str
    amount: int
    day: int
    memo: str = ""
    tags: list[str] = field(default_factory=list)
