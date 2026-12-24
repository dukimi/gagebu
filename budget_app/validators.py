"""문자열 입력을 검사하고 정리합니다."""

from collections.abc import Collection
from datetime import datetime

from budget_app.errors import ValidationError
from budget_app.models import TransactionType

MAX_CATEGORY_LENGTH = 20


def parse_date(text: str) -> str:
    """실제로 존재하는 YYYY-MM-DD 날짜만 통과시킵니다."""
    value = text.strip()
    error = ValidationError(
        "날짜 형식이 올바르지 않습니다 (YYYY-MM-DD).", "예: 2024-01-15"
    )
    try:
        parsed = datetime.strptime(value, "%Y-%m-%d").date()
    except ValueError:
        raise error from None
    if parsed.isoformat() != value:  # 2024-1-5 같은 입력을 거부
        raise error
    return value


def parse_month(text: str) -> str:
    """YYYY-MM 형식의 월만 통과시킵니다."""
    value = text.strip()
    try:
        parse_date(f"{value}-01")
    except ValidationError:
        raise ValidationError(
            "월 형식이 올바르지 않습니다 (YYYY-MM).", "예: 2024-01"
        ) from None
    return value


def parse_amount(text: str) -> int:
    """1 이상의 정수 금액을 반환합니다."""
    value = text.strip()
    if not (value.isascii() and value.isdigit()) or int(value) <= 0:
        raise ValidationError(
            "금액은 1 이상의 정수여야 합니다.", "쉼표 없이 숫자만 입력하세요. 예: 15000"
        )
    return int(value)


def parse_type(text: str) -> TransactionType:
    """income 또는 expense를 반환합니다."""
    value = text.strip().lower()
    if value == "income":
        return "income"
    if value == "expense":
        return "expense"
    raise ValidationError("허용되지 않은 타입입니다.", "income 또는 expense를 입력하세요.")


def parse_category_name(text: str) -> str:
    """카테고리 이름의 형식을 검사하고 소문자로 바꿉니다."""
    value = text.strip().lower()
    if not value or "," in value or len(value) > MAX_CATEGORY_LENGTH:
        raise ValidationError(
            "카테고리 이름이 올바르지 않습니다.", "쉼표 없이 1~20자로 입력하세요."
        )
    return value


def parse_registered_category(text: str, categories: Collection[str]) -> str:
    """등록된 카테고리만 통과시킵니다."""
    value = parse_category_name(text)
    if value not in categories:
        raise ValidationError(
            f"등록되지 않은 카테고리입니다: {value}",
            "category add 명령으로 먼저 등록하세요.",
        )
    return value


def validate_period(date_from: str | None, date_to: str | None) -> None:
    """시작일이 종료일보다 늦으면 거부합니다. (날짜는 검증된 값)"""
    if date_from and date_to and date_from > date_to:
        raise ValidationError(
            "시작일이 종료일보다 늦습니다.", "-from 값이 -to 값보다 앞서야 합니다."
        )


def normalize_memo(text: str) -> str:
    """줄바꿈을 공백으로 바꿉니다."""
    return " ".join(text.splitlines()).strip()


def parse_tags(text: str) -> list[str]:
    """쉼표로 나눈 뒤 공백, 빈 값, 중복을 제거합니다."""
    tags = (part.strip() for part in text.split(","))
    return list(dict.fromkeys(tag for tag in tags if tag))


def parse_positive_int(text: str) -> int:
    """1 이상의 정수를 반환합니다. (-limit 등)"""
    value = text.strip()
    if not (value.isascii() and value.isdigit()) or int(value) <= 0:
        raise ValidationError("1 이상의 정수를 입력해야 합니다.", "예: -limit 10")
    return int(value)


def parse_day(text: str) -> int:
    """매월 며칠인지(1~31)를 반환합니다."""
    value = text.strip()
    if not (value.isascii() and value.isdigit()) or not 1 <= int(value) <= 31:
        raise ValidationError("날짜는 1~31 사이의 숫자여야 합니다.", "예: 25")
    return int(value)