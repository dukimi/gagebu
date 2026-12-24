"""명령과 옵션을 정의하고 실행합니다."""

import argparse
from collections.abc import Callable
from pathlib import Path
from typing import NoReturn

from budget_app import validators
from budget_app.decorators import (
    handle_errors,
    log_execution,
    measure_time,
    setup_logging,
)
from budget_app.errors import BudgetError, ValidationError
from budget_app.formatter import (
    format_budgets,
    format_recurring,
    format_summary,
    format_transactions,
)
from budget_app.models import SearchFilter, TransactionChanges
from budget_app.prompts import ask, ask_recurring, ask_transaction
from budget_app.repositories import create_backup, initialize
from budget_app.services import (
    BudgetService,
    CategoryService,
    RecurringService,
)

COMMANDS = {
    "add": "거래 추가",
    "list": "거래 목록",
    "search": "거래 검색",
    "summary": "월별 요약",
    "budget": "예산 설정/조회",
    "category": "카테고리 관리",
    "update": "거래 수정",
    "delete": "거래 삭제",
    "import": "CSV 가져오기",
    "export": "CSV 내보내기",
    "backup": "데이터 백업",
    "recurring": "반복 내역",
}


class Parser(argparse.ArgumentParser):
    """-help를 쓰고, 입력 오류를 ValidationError로 바꾸는 파서."""

    def __init__(self, *args, **kwargs) -> None:
        kwargs["add_help"] = False
        kwargs["allow_abbrev"] = False
        super().__init__(*args, **kwargs)
        self.add_argument("-help", action="help", help="사용법을 출력합니다")

    def error(self, message: str) -> NoReturn:
        raise ValidationError(
            f"명령 또는 옵션이 올바르지 않습니다: {message}",
            f"{self.prog} -help 로 사용법을 확인하세요.",
        )


def build_parser() -> Parser:
    parser = Parser(prog="python -m budget_app", description="나만의 용돈 기입장")
    parser.add_argument("-datadir", default="./data", help="저장 폴더 (기본: ./data)")

    subparsers = parser.add_subparsers(dest="command", metavar="command")
    for name, description in COMMANDS.items():
        sub = subparsers.add_parser(name, help=description, description=description)
        # 명령 앞에서 준 값을 덮어쓰지 않도록 SUPPRESS를 사용
        sub.add_argument("-datadir", default=argparse.SUPPRESS, help="저장 폴더")
        if name == "category":
            add_category_actions(sub)
        elif name == "list":
            sub.add_argument("-limit", default="10", help="출력 건수 (기본: 10)")
        elif name == "search":
            add_search_options(sub)
        elif name == "update":
            add_update_options(sub)
        elif name == "summary":
            sub.add_argument("-month", required=True, help="YYYY-MM")
            sub.add_argument("-top", default="5", help="지출 상위 개수 (기본: 5)")
        elif name == "budget":
            add_budget_actions(sub)
        elif name == "import":
            sub.add_argument(
                "-from", dest="csv_path", required=True, help="가져올 CSV"
            )
        elif name == "export":
            add_export_options(sub)
        elif name == "recurring":
            add_recurring_actions(sub)
        elif name == "delete":
            sub.add_argument("-id", required=True, help="거래 id")
    return parser


def add_category_actions(parser: argparse.ArgumentParser) -> None:
    actions = parser.add_subparsers(dest="action", metavar="action", required=True)
    for action, description in (("add", "추가"), ("list", "목록"), ("remove", "삭제")):
        sub = actions.add_parser(action, help=description, description=description)
        sub.add_argument("-datadir", default=argparse.SUPPRESS, help="저장 폴더")
        if action != "list":
            sub.add_argument("-name", help="카테고리 이름 (생략하면 입력받음)")


def run_category(args: argparse.Namespace, data_dir: Path) -> int:
    service = CategoryService(data_dir)
    if args.action == "list":
        for name in service.list_names():
            print(f"- {name}")
        return 0

    name = args.name
    if name is None:
        name = ask("카테고리명: ", validators.parse_category_name)

    if args.action == "add":
        print(f"[저장 완료] category={service.add(name)}")
    else:
        print(f"[삭제 완료] category={service.remove(name)}")
    return 0


def run_add(args: argparse.Namespace, data_dir: Path) -> int:
    service = BudgetService(data_dir)
    draft = ask_transaction(service.category_names())
    print(f"[저장 완료] id={service.add(draft).id}")
    return 0


def run_list(args: argparse.Namespace, data_dir: Path) -> int:
    limit = validators.parse_positive_int(args.limit)
    print(format_transactions(BudgetService(data_dir).latest(limit)))
    return 0

def add_search_options(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("-from", dest="date_from", help="시작일 YYYY-MM-DD")
    parser.add_argument("-to", dest="date_to", help="종료일 YYYY-MM-DD")
    parser.add_argument("-category", help="카테고리")
    parser.add_argument("-type", help="income 또는 expense")
    parser.add_argument("-q", help="메모 키워드")
    parser.add_argument("-tag", help="태그")
    parser.add_argument("-limit", help="출력 건수 (생략하면 전부)")


def build_filter(args: argparse.Namespace, categories: list[str]) -> SearchFilter:
    """옵션 값을 검증해 검색 조건으로 만듭니다."""
    values = (args.date_from, args.date_to, args.category, args.type, args.q, args.tag)
    if all(value is None for value in values):
        raise ValidationError(
            "검색 조건이 없습니다.", "조건 없이 보려면 list 를 사용하세요."
        )
    for value in (args.q, args.tag):
        if value is not None and not value.strip():
            raise ValidationError("검색어가 비어 있습니다.", "찾을 값을 입력하세요.")

    condition = SearchFilter(
        date_from=None if args.date_from is None
        else validators.parse_date(args.date_from),
        date_to=None if args.date_to is None
        else validators.parse_date(args.date_to),
        category=None if args.category is None
        else validators.parse_registered_category(args.category, categories),
        type=None if args.type is None else validators.parse_type(args.type),
        keyword=None if args.q is None else args.q.strip(),
        tag=None if args.tag is None else args.tag.strip(),
    )
    validators.validate_period(condition.date_from, condition.date_to)
    return condition


def run_search(args: argparse.Namespace, data_dir: Path) -> int:
    service = BudgetService(data_dir)
    condition = build_filter(args, service.category_names())
    limit = None if args.limit is None else validators.parse_positive_int(args.limit)
    print(format_transactions(service.search(condition, limit)))
    return 0

def add_update_options(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("-id", required=True, help="거래 id")
    parser.add_argument("-date", help="날짜 YYYY-MM-DD")
    parser.add_argument("-type", help="income 또는 expense")
    parser.add_argument("-category", help="카테고리")
    parser.add_argument("-amount", help="금액")
    parser.add_argument("-memo", help="메모 (-memo= 는 비우기)")
    parser.add_argument("-tags", help="태그 전체 교체 (-tags= 는 비우기)")


def build_changes(
    args: argparse.Namespace, categories: list[str]
) -> TransactionChanges:
    """전달한 옵션만 검증해 담습니다. 빈 문자열도 '전달한 값'입니다."""
    values = (args.date, args.type, args.category, args.amount, args.memo, args.tags)
    if all(value is None for value in values):
        raise ValidationError(
            "바꿀 항목이 없습니다.", "-amount, -memo 처럼 바꿀 값을 지정하세요."
        )
    return TransactionChanges(
        date=None if args.date is None else validators.parse_date(args.date),
        type=None if args.type is None else validators.parse_type(args.type),
        category=None if args.category is None
        else validators.parse_registered_category(args.category, categories),
        amount=None if args.amount is None else validators.parse_amount(args.amount),
        memo=None if args.memo is None else validators.normalize_memo(args.memo),
        tags=None if args.tags is None else validators.parse_tags(args.tags),
    )


def run_update(args: argparse.Namespace, data_dir: Path) -> int:
    service = BudgetService(data_dir)
    changes = build_changes(args, service.category_names())
    updated = service.update(args.id.strip().upper(), changes)
    print(f"[수정 완료] id={updated.id}")
    print(format_transactions([updated]))
    return 0


def run_delete(args: argparse.Namespace, data_dir: Path) -> int:
    transaction_id = args.id.strip().upper()
    BudgetService(data_dir).delete(transaction_id)
    print(f"[삭제 완료] id={transaction_id}")
    return 0

def add_budget_actions(parser: argparse.ArgumentParser) -> None:
    actions = parser.add_subparsers(dest="action", metavar="action", required=True)
    for action, description in (("set", "예산 저장"), ("list", "예산 조회")):
        sub = actions.add_parser(action, help=description, description=description)
        sub.add_argument("-datadir", default=argparse.SUPPRESS, help="저장 폴더")
        if action == "set":
            sub.add_argument("-month", required=True, help="YYYY-MM")
            sub.add_argument("-amount", required=True, help="예산 금액")


def run_budget(args: argparse.Namespace, data_dir: Path) -> int:
    service = BudgetService(data_dir)
    if args.action == "list":
        print(format_budgets(service.list_budgets()))
        return 0
    month = validators.parse_month(args.month)
    amount = validators.parse_amount(args.amount)
    budget = service.set_budget(month, amount)
    print(f"[저장 완료] {budget.month} 예산 {budget.amount:,}원")
    return 0


def run_summary(args: argparse.Namespace, data_dir: Path) -> int:
    month = validators.parse_month(args.month)
    top = validators.parse_positive_int(args.top)
    summary = BudgetService(data_dir).summarize(month, top)
    print(format_summary(summary, top))
    return 0

def add_export_options(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("-out", required=True, help="저장할 CSV")
    parser.add_argument("-month", help="YYYY-MM")
    parser.add_argument("-from", dest="date_from", help="시작일 YYYY-MM-DD")
    parser.add_argument("-to", dest="date_to", help="종료일 YYYY-MM-DD")


def run_import(args: argparse.Namespace, data_dir: Path) -> int:
    result = BudgetService(data_dir).import_csv(Path(args.csv_path))
    for line_number, reason in result.skipped:
        print(f"[건너뜀] {line_number}행: {reason}")
    print(f"[완료] imported={result.imported}, skipped={len(result.skipped)}")
    if result.skipped and not result.imported:
        raise BudgetError("가져온 거래가 없습니다.", "건너뛴 행의 이유를 확인하세요.")
    return 0


def run_export(args: argparse.Namespace, data_dir: Path) -> int:
    has_from, has_to = args.date_from is not None, args.date_to is not None
    if has_from != has_to or (args.month is None and not has_from):
        raise ValidationError(
            "기간 조건이 필요합니다.", "-month 또는 -from 과 -to 를 함께 지정하세요."
        )
    month = None if args.month is None else validators.parse_month(args.month)
    condition = SearchFilter(
        date_from=validators.parse_date(args.date_from) if has_from else None,
        date_to=validators.parse_date(args.date_to) if has_to else None,
    )
    validators.validate_period(condition.date_from, condition.date_to)
    count = BudgetService(data_dir).export_csv(Path(args.out), condition, month)
    print(f"[완료] {args.out} ({count} records)")
    return 0

def run_backup(args: argparse.Namespace, data_dir: Path) -> int:
    print(f"[백업 완료] {create_backup(data_dir)}")
    return 0

def add_recurring_actions(parser: argparse.ArgumentParser) -> None:
    actions = parser.add_subparsers(dest="action", metavar="action", required=True)
    descriptions = {"add": "등록", "list": "목록", "remove": "삭제", "run": "생성"}
    for action, description in descriptions.items():
        sub = actions.add_parser(action, help=description, description=description)
        sub.add_argument("-datadir", default=argparse.SUPPRESS, help="저장 폴더")
        if action == "remove":
            sub.add_argument("-id", required=True, help="규칙 id")
        elif action == "run":
            sub.add_argument("-month", required=True, help="YYYY-MM")


def run_recurring(args: argparse.Namespace, data_dir: Path) -> int:
    service = RecurringService(data_dir)
    if args.action == "add":
        rule = service.add(ask_recurring(service.category_names()))
        print(f"[저장 완료] id={rule.id}")
    elif args.action == "list":
        print(format_recurring(service.list_rules()))
    elif args.action == "remove":
        rule_id = args.id.strip().upper()
        service.remove(rule_id)
        print(f"[삭제 완료] id={rule_id}")
    else:
        month = validators.parse_month(args.month)
        created, skipped = service.run(month)
        print(f"[완료] {month} 생성={created}, 건너뜀={skipped}")
    return 0

HANDLERS: dict[str, Callable[[argparse.Namespace, Path], int]] = {
    "add": run_add,
    "list": run_list,
    "category": run_category,
    "search": run_search,
    "update": run_update,
    "delete": run_delete,
    "budget": run_budget,
    "summary": run_summary,
    "import": run_import,
    "export": run_export,
    "backup": run_backup,
    "recurring": run_recurring,
}


@log_execution
@measure_time
def run_command(args: argparse.Namespace) -> int:
    data_dir = Path(args.datadir)
    if initialize(data_dir):
        print(f"[안내] 저장 파일을 초기화했습니다: {args.datadir}")
    handler = HANDLERS.get(args.command)
    if handler is None:
        raise BudgetError(
            f"아직 구현되지 않은 명령입니다: {args.command}",
            "README의 구현 로드맵을 확인하세요.",
        )
    return handler(args, data_dir)


@handle_errors
def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command is None:
        parser.print_help()
        return 0
    setup_logging(Path(args.datadir))
    return run_command(args)