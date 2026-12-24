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
