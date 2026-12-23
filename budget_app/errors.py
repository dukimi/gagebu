"""사용자에게 보여 줄 예외를 정의합니다."""


class BudgetError(Exception):
    """원인, 해결 힌트, 종료 코드를 가진 기본 예외."""

    exit_code: int = 1

    def __init__(self, message: str, hint: str = "") -> None:
        super().__init__(message)
        self.message = message
        self.hint = hint


class ValidationError(BudgetError):
    """입력값이 규칙에 맞지 않을 때 발생합니다."""

    exit_code = 2