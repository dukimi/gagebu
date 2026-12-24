"""예외 처리, 실행 로그, 시간 측정 데코레이터를 정의합니다."""

import argparse
import logging
import sys
import time
from collections.abc import Callable
from functools import wraps
from pathlib import Path
from typing import ParamSpec

from budget_app.errors import BudgetError

P = ParamSpec("P")
Command = Callable[[argparse.Namespace], int]

logger = logging.getLogger("budget_app")
logger.setLevel(logging.INFO)
logger.propagate = False
logger.addHandler(logging.NullHandler())  # 로그가 화면에 새지 않게 함


def setup_logging(data_dir: Path) -> None:
    """data_dir/app.log에 로그를 쓰도록 준비합니다."""
    data_dir.mkdir(parents=True, exist_ok=True)
    handler = logging.FileHandler(data_dir / "app.log", encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    logger.addHandler(handler)


def close_logging() -> None:
    """열어 둔 로그 파일을 닫습니다."""
    for handler in list(logger.handlers):
        if isinstance(handler, logging.FileHandler):
            logger.removeHandler(handler)
            handler.close()


def _print_error(message: str, hint: str) -> None:
    print(f"[오류] {message}", file=sys.stderr)
    print(f"[힌트] {hint}", file=sys.stderr)


def handle_errors(func: Callable[P, int]) -> Callable[P, int]:
    """예외를 오류 메시지와 종료 코드로 바꿉니다."""

    @wraps(func)
    def wrapper(*args: P.args, **kwargs: P.kwargs) -> int:
        try:
            return func(*args, **kwargs)
        except BudgetError as error:
            _print_error(error.message, error.hint)
            return error.exit_code
        except KeyboardInterrupt:
            _print_error("사용자가 취소했습니다.", "필요하면 명령을 다시 실행하세요.")
            return 130
        except EOFError:
            _print_error("입력이 중간에 끊겼습니다.", "명령을 다시 실행해 끝까지 입력하세요.")
            return 1
        except OSError as error:
            logger.exception("파일 처리 실패")
            _print_error(
                f"파일을 처리할 수 없습니다: {error.filename}",
                "경로와 권한, 다른 프로그램이 파일을 열고 있는지 확인하세요.",
            )
            return 1
        except Exception:
            logger.exception("예상하지 못한 오류")
            _print_error("예상하지 못한 오류가 발생했습니다.", "데이터 폴더의 app.log를 확인하세요.")
            return 1
        finally:
            close_logging()

    return wrapper


def log_execution(func: Command) -> Command:
    """명령 이름과 성공, 실패를 기록합니다."""

    @wraps(func)
    def wrapper(args: argparse.Namespace) -> int:
        logger.info("시작: %s", args.command)
        try:
            code = func(args)
        except BaseException:
            logger.info("실패: %s", args.command)
            raise
        logger.info("종료: %s (코드 %d)", args.command, code)
        return code

    return wrapper


def measure_time(func: Command) -> Command:
    """명령의 실행 시간을 기록합니다."""

    @wraps(func)
    def wrapper(args: argparse.Namespace) -> int:
        started = time.perf_counter()
        try:
            return func(args)
        finally:
            logger.info("실행 시간: %.3f초", time.perf_counter() - started)

    return wrapper
