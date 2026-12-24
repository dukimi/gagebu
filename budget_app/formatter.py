"""표와 금액을 화면에 보기 좋게 만듭니다."""

import unicodedata
from collections.abc import Collection

from budget_app.models import (
    Budget,
    MonthlySummary,
    RecurringRule,
    Transaction,
)

MAX_MEMO_WIDTH = 30


def display_width(text: str) -> int:
    """터미널에서 차지하는 칸 수. 한글은 두 칸입니다."""
    return sum(2 if unicodedata.east_asian_width(c) in "WF" else 1 for c in text)


def truncate(text: str, max_width: int) -> str:
    """max_width를 넘으면 ...로 줄입니다."""
    if display_width(text) <= max_width:
        return text
    result = ""
    for char in text:
        if display_width(result + char) > max_width - 3:
            break
        result += char
    return result + "..."


def format_table(
    headers: list[str],
    rows: list[list[str]],
    right_columns: Collection[int] = (),
) -> str:
    widths = [
        max(display_width(row[i]) for row in [headers, *rows])
        for i in range(len(headers))
    ]

    def format_row(row: list[str]) -> str:
        cells = []
        for i, text in enumerate(row):
            padding = " " * (widths[i] - display_width(text))
            cells.append(padding + text if i in right_columns else text + padding)
        return " | ".join(cells).rstrip()

    separator = "-+-".join("-" * width for width in widths)
    return "\n".join([format_row(headers), separator, *map(format_row, rows)])


def format_transactions(transactions: list[Transaction]) -> str:
    if not transactions:
        return "데이터 없음"
    headers = ["ID", "날짜", "구분", "카테고리", "금액", "메모", "태그"]
    rows = [
        [
            t.id,
            t.date,
            t.type,
            t.category,
            f"{t.amount:,}",
            truncate(t.memo.replace("\t", " "), MAX_MEMO_WIDTH),
            ",".join(t.tags).replace("\t", " "),
        ]
        for t in transactions
    ]
    return format_table(headers, rows, right_columns={4})


def format_budgets(budgets: list[Budget]) -> str:
    if not budgets:
        return "데이터 없음"
    rows = [[b.month, f"{b.amount:,}"] for b in budgets]
    return format_table(["월", "예산"], rows, right_columns={1})


def format_summary(summary: MonthlySummary, top: int) -> str:
    if summary.count == 0:
        lines = [f"{summary.month}: 데이터 없음"]
        if summary.budget is not None:
            lines.append(f"예산: {summary.budget:,}원")
        return "\n".join(lines)

    lines = [
        f"총 수입: {summary.total_income:,}원",
        f"총 지출: {summary.total_expense:,}원",
        f"잔액: {summary.balance:,}원",
    ]
    if summary.budget is not None:
        lines.append(
            f"예산: {summary.budget:,}원 (사용률 {summary.usage_rate:.1f}%)"
        )
        if summary.over_amount:
            lines.append(f"[경고] 예산을 {summary.over_amount:,}원 초과했습니다.")

    lines.append(f"지출 TOP {top}")
    if not summary.top_categories:
        lines.append("지출 없음")
    for rank, (category, amount) in enumerate(summary.top_categories, start=1):
        lines.append(f"{rank}) {category} {amount:,}원")
    return "\n".join(lines)


def format_recurring(rules: list[RecurringRule]) -> str:
    if not rules:
        return "데이터 없음"
    headers = ["ID", "매월", "구분", "카테고리", "금액", "메모", "태그"]
    rows = [
        [
            r.id,
            f"{r.day}일",
            r.type,
            r.category,
            f"{r.amount:,}",
            truncate(r.memo.replace("\t", " "), MAX_MEMO_WIDTH),
            ",".join(r.tags).replace("\t", " "),
        ]
        for r in rules
    ]
    return format_table(headers, rows, right_columns={1, 4})
