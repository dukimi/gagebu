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
from budget_app.formatter import format_transactions
from budget_app.prompts import ask, ask_transaction
from budget_app.repositories import initialize
from budget_app.services import BudgetService, CategoryService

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


HANDLERS: dict[str, Callable[[argparse.Namespace, Path], int]] = {
    "add": run_add,
    "list": run_list,
    "category": run_category,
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