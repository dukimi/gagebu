"""CSV 파일을 읽고 씁니다."""

import csv
import os
import tempfile
from collections.abc import Iterable, Iterator
from pathlib import Path

from budget_app.errors import BudgetError
from budget_app.models import Transaction

REQUIRED_COLUMNS = ("date", "type", "category", "amount")
COLUMNS = (*REQUIRED_COLUMNS, "memo", "tags")


def read_rows(path: Path) -> Iterator[tuple[int, dict[str, str]]]:
    """(줄 번호, 행)을 한 행씩 돌려줍니다."""
    try:
        # utf-8-sig: Excel이 붙이는 BOM도 허용
        with path.open(encoding="utf-8-sig", newline="") as file:
            reader = csv.DictReader(file)
            header = [name.strip() for name in reader.fieldnames or []]
            missing = [name for name in REQUIRED_COLUMNS if name not in header]
            if missing:
                raise BudgetError(
                    f"CSV에 필수 컬럼이 없습니다: {', '.join(missing)}",
                    f"첫 줄에 {','.join(COLUMNS)} 헤더를 넣으세요.",
                )
            reader.fieldnames = header
            for row in reader:
                yield reader.line_num, {k: row.get(k) or "" for k in COLUMNS}
    except UnicodeDecodeError:
        raise BudgetError(
            f"CSV 파일이 UTF-8이 아닙니다: {path}",
            "'CSV UTF-8' 형식으로 다시 저장하세요.",
        ) from None
    except csv.Error:
        raise BudgetError(
            f"CSV 형식을 읽을 수 없습니다: {path}", "따옴표가 짝이 맞는지 확인하세요."
        ) from None


def write_transactions(path: Path, transactions: Iterable[Transaction]) -> int:
    """임시 파일에 쓴 뒤 교체하고, 저장한 건수를 반환합니다."""
    handle, temp_name = tempfile.mkstemp(dir=path.parent, suffix=".tmp")
    temp_path = Path(temp_name)
    count = 0
    try:
        with os.fdopen(handle, "w", encoding="utf-8", newline="") as file:
            writer = csv.writer(file)
            writer.writerow(COLUMNS)
            for t in transactions:
                writer.writerow(
                    [t.date, t.type, t.category, t.amount, t.memo, ",".join(t.tags)]
                )
                count += 1
            file.flush()
            os.fsync(file.fileno())
        os.replace(temp_path, path)
    finally:
        temp_path.unlink(missing_ok=True)
    return count