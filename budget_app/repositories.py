"""JSONL 파일을 읽고 안전하게 저장합니다."""

import json
import os
import tempfile
import zipfile
from datetime import datetime
from collections.abc import Iterable, Iterator
from dataclasses import asdict
from pathlib import Path
from typing import Any

from budget_app import validators
from budget_app.errors import BudgetError, CorruptedFileError, ValidationError
from budget_app.models import Budget, RecurringRule, Transaction

TRANSACTIONS_FILE = "transactions.jsonl"
CATEGORIES_FILE = "categories.jsonl"
BUDGETS_FILE = "budgets.jsonl"
RECURRING_FILE = "recurring.jsonl"
META_FILE = "meta.jsonl"
DATA_FILES = (
    TRANSACTIONS_FILE,
    CATEGORIES_FILE,
    BUDGETS_FILE,
    RECURRING_FILE,
    META_FILE,
)
DEFAULT_CATEGORIES = ("food", "transport", "rent", "salary", "etc")


def read_jsonl(path: Path) -> Iterator[tuple[int, dict[str, Any]]]:
    """(줄 번호, dict)를 한 줄씩 돌려줍니다."""
    if not path.exists():
        return
    line_number = 0
    with path.open(encoding="utf-8-sig") as file:
        try:
            for line in file:
                line_number += 1
                if not line.strip():
                    continue
                record = json.loads(line)
                if not isinstance(record, dict):
                    raise CorruptedFileError(path.name, line_number)
                yield line_number, record
        except json.JSONDecodeError:
            raise CorruptedFileError(path.name, line_number) from None
        except UnicodeDecodeError:
            raise CorruptedFileError(path.name, line_number + 1) from None


def _to_line(record: dict[str, Any]) -> str:
    return json.dumps(record, ensure_ascii=False) + "\n"


def _ends_without_newline(path: Path) -> bool:
    if not path.exists() or path.stat().st_size == 0:
        return False
    with path.open("rb") as file:
        file.seek(-1, os.SEEK_END)
        return file.read(1) != b"\n"


def append_jsonl(path: Path, record: dict[str, Any]) -> None:
    """파일 끝에 한 줄을 추가합니다."""
    prefix = "\n" if _ends_without_newline(path) else ""
    with path.open("a", encoding="utf-8", newline="\n") as file:
        file.write(prefix + _to_line(record))
        file.flush()
        os.fsync(file.fileno())


def write_jsonl_atomic(path: Path, records: Iterable[dict[str, Any]]) -> None:
    """임시 파일에 모두 쓴 뒤 원본과 교체합니다."""
    handle, temp_name = tempfile.mkstemp(dir=path.parent, suffix=".tmp")
    temp_path = Path(temp_name)
    try:
        with os.fdopen(handle, "w", encoding="utf-8", newline="\n") as file:
            for record in records:
                file.write(_to_line(record))
            file.flush()
            os.fsync(file.fileno())
        os.replace(temp_path, path)
    finally:
        temp_path.unlink(missing_ok=True)


def initialize(data_dir: Path) -> bool:
    """없는 폴더와 파일을 만들고, 새로 만든 것이 있으면 True를 반환합니다."""
    data_dir.mkdir(parents=True, exist_ok=True)
    created = False
    for name in DATA_FILES:
        path = data_dir / name
        if not path.exists():
            path.touch()
            created = True

    categories = CategoryStore(data_dir)
    if not categories.load():
        categories.save(DEFAULT_CATEGORIES)
        created = True
    return created

def create_backup(data_dir: Path, now: datetime | None = None) -> Path:
    """저장 파일(*.jsonl)을 zip으로 묶고 그 경로를 반환합니다."""
    backup_dir = data_dir / "backups"
    backup_dir.mkdir(exist_ok=True)
    stem = f"backup-{(now or datetime.now()):%Y%m%d-%H%M%S}"

    path = backup_dir / f"{stem}.zip"
    number = 0
    while path.exists():  # 같은 초에 실행하면 -1, -2를 붙임
        number += 1
        path = backup_dir / f"{stem}-{number}.zip"

    try:
        # "x" 모드는 이미 있는 파일을 덮어쓰지 않습니다.
        with zipfile.ZipFile(path, "x", zipfile.ZIP_DEFLATED) as archive:
            for source in sorted(data_dir.glob("*.jsonl")):
                archive.write(source, arcname=source.name)
        with zipfile.ZipFile(path) as archive:  # 다시 열어 손상 확인
            if archive.testzip() is not None:
                raise BudgetError("백업 파일이 손상되었습니다.", "다시 실행해 주세요.")
    except BaseException:
        path.unlink(missing_ok=True)
        raise
    return path

class CategoryStore:
    """카테고리 파일을 담당합니다."""

    def __init__(self, data_dir: Path) -> None:
        self.path = data_dir / CATEGORIES_FILE

    def load(self) -> list[str]:
        names: list[str] = []
        for line_number, record in read_jsonl(self.path):
            name = record.get("name")
            if not isinstance(name, str):
                raise CorruptedFileError(self.path.name, line_number)
            names.append(name)
        return names

    def save(self, names: Iterable[str]) -> None:
        write_jsonl_atomic(self.path, ({"name": name} for name in names))

class BudgetStore:
    """예산 파일을 담당합니다."""

    def __init__(self, data_dir: Path) -> None:
        self.path = data_dir / BUDGETS_FILE

    def load(self) -> list[Budget]:
        budgets: list[Budget] = []
        for line_number, record in read_jsonl(self.path):
            month, amount = record.get("month"), record.get("amount")
            if not isinstance(month, str) or type(amount) is not int or amount <= 0:
                raise CorruptedFileError(self.path.name, line_number)
            budgets.append(Budget(month, amount))
        return budgets

    def save(self, budgets: Iterable[Budget]) -> None:
        write_jsonl_atomic(
            self.path,
            ({"month": b.month, "amount": b.amount} for b in budgets),
        )

class RecurringStore:
    """반복 규칙 파일을 담당합니다."""

    def __init__(self, data_dir: Path) -> None:
        self.path = data_dir / RECURRING_FILE

    def load(self) -> list[RecurringRule]:
        rules: list[RecurringRule] = []
        for line_number, record in read_jsonl(self.path):
            try:
                rule = RecurringRule(**record)
                int(rule.id.removeprefix("RC-"))
                validators.parse_type(rule.type)
                if type(rule.amount) is not int or rule.amount <= 0:
                    raise ValueError("amount")
                if type(rule.day) is not int or not 1 <= rule.day <= 31:
                    raise ValueError("day")
            except (TypeError, ValueError, AttributeError, ValidationError):
                raise CorruptedFileError(self.path.name, line_number) from None
            rules.append(rule)
        return rules

    def save(self, rules: Iterable[RecurringRule]) -> None:
        write_jsonl_atomic(self.path, (asdict(rule) for rule in rules))

class IdSequence:
    """마지막으로 발급한 번호를 meta 파일에 기록합니다."""

    def __init__(self, data_dir: Path) -> None:
        self.path = data_dir / META_FILE

    def _load(self) -> dict[str, int]:
        numbers: dict[str, int] = {}
        for line_number, record in read_jsonl(self.path):
            name, last = record.get("name"), record.get("last")
            if not isinstance(name, str) or not isinstance(last, int):
                raise CorruptedFileError(self.path.name, line_number)
            numbers[name] = last
        return numbers

    def next_number(self, name: str, largest_in_file: int, count: int = 1) -> int:
        """번호 count개를 예약하고 첫 번호를 반환합니다."""
        numbers = self._load()
        first = max(numbers.get(name, 0), largest_in_file) + 1
        numbers[name] = first + count - 1
        write_jsonl_atomic(
            self.path,
            ({"name": key, "last": value} for key, value in numbers.items()),
        )
        return first


def _id_number(transaction_id: str) -> int:
    return int(transaction_id.removeprefix("TX-"))


class TransactionRepository:
    """거래 파일을 담당합니다."""

    def __init__(self, data_dir: Path) -> None:
        self.path = data_dir / TRANSACTIONS_FILE
        self.sequence = IdSequence(data_dir)

    def iter_all(self) -> Iterator[Transaction]:
        """거래를 한 건씩 읽어 돌려줍니다."""
        for line_number, record in read_jsonl(self.path):
            try:
                transaction = Transaction.from_dict(record)
                _id_number(transaction.id)
                validators.parse_date(transaction.date)
                validators.parse_type(transaction.type)
                if type(transaction.amount) is not int or transaction.amount <= 0:
                    raise ValueError("amount")
            except (KeyError, TypeError, ValueError, AttributeError, ValidationError):
                raise CorruptedFileError(self.path.name, line_number) from None
            yield transaction

    def next_ids(self, count: int) -> list[str]:
        largest = max((_id_number(t.id) for t in self.iter_all()), default=0)
        first = self.sequence.next_number("transaction", largest, count)
        return [f"TX-{number:06d}" for number in range(first, first + count)]

    def next_id(self) -> str:
        return self.next_ids(1)[0]

    def append(self, transaction: Transaction) -> None:
        append_jsonl(self.path, transaction.to_dict())

    def replace_all(self, transactions: Iterable[Transaction]) -> None:
        write_jsonl_atomic(self.path, (t.to_dict() for t in transactions))
