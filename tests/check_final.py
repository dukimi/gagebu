"""STEP 12 최종 점검: 인수 시나리오, -help, 표준 라이브러리 import를 확인합니다."""

import ast
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ENV = {**os.environ, "PYTHONIOENCODING": "utf-8"}

CSV = """date,type,category,amount,memo,tags
2024-01-05,expense,rent,150000,월세,fixed
2024-01-15,expense,food,45000,점심,"meal,friend"
2024-01-25,income,salary,3000000,1월 월급,fixed
2024-01-28,expense,transport,20000,교통카드 충전,
2024-02-30,expense,food,10000,잘못된 날짜,
"""

failures: list[str] = []


def run(args: list[str], stdin: str = "") -> tuple[int, str]:
    done = subprocess.run(
        [sys.executable, "-m", "budget_app", *args],
        cwd=ROOT, env=ENV, input=stdin, capture_output=True, encoding="utf-8",
    )
    return done.returncode, done.stdout + done.stderr


def check(label: str, ok: bool, detail: str = "") -> None:
    print(("통과" if ok else "실패"), label)
    if not ok:
        failures.append(label)
        print(detail)


def scenario(temp: Path) -> None:
    source, target = temp / "import.csv", temp / "export.csv"
    source.write_text(CSV, encoding="utf-8")
    data = ["-datadir", str(temp / "demo-data")]
    rule = "expense\nrent\n150000\n31\n\n\n"
    summary = ["summary", "-month", "2024-01"]

    # (명령, 기대 종료 코드, 출력에 있어야 하는 글자, 입력)
    steps = [
        ("category list", 0, ["초기화", "- etc", "- food", "- rent", "- salary", "- transport"], ""),
        (["import", "-from", str(source)], 0, ["imported=4, skipped=1", "6행"], ""),
        ("list -limit 3", 0, ["TX-000004", "TX-000003", "TX-000002"], ""),
        ("search -tag fixed -type expense", 0, ["TX-000001"], ""),
        ("budget set -month 2024-01 -amount 200000", 0, ["저장 완료"], ""),
        ([*summary, "-top", "3"], 0, ["215,000원", "107.5%", "15,000원 초과"], ""),
        ("update -id TX-000002 -amount 15000", 0, ["수정 완료"], ""),
        (summary, 0, ["185,000원", "92.5%"], ""),
        ("backup", 0, ["백업 완료", ".zip"], ""),
        ("delete -id TX-000004", 0, ["삭제 완료"], ""),
        ("delete -id TX-000004", 1, ["없는 데이터"], ""),
        ("category remove -name food", 1, ["사용 중"], ""),
        ("recurring add", 0, ["RC-0001"], rule),
        ("recurring run -month 2024-02", 0, ["생성=1"], ""),
        ("recurring run -month 2024-02", 0, ["생성=0, 건너뜀=1"], ""),
        (["export", "-out", str(target), "-month", "2024-01"], 0, ["3 records"], ""),
        (["export", "-out", str(target)], 2, ["기간 조건"], ""),
        ("summary -month 2024-03", 0, ["데이터 없음"], ""),
    ]
    for number, (command, code, expected, stdin) in enumerate(steps, start=1):
        args = command.split() if isinstance(command, str) else command
        actual, output = run([*args, *data], stdin)
        ok = actual == code and all(text in output for text in expected)
        check(f"시나리오 {number:2}: {' '.join(args[:2])}", ok, output)

    _, output = run(["search", "-category", "rent", *data])
    check("31일 규칙이 2024-02-29로 생성", "2024-02-29" in output, output)


def check_help() -> None:
    commands = [
        "", "add", "list", "search", "summary", "update", "delete", "import",
        "export", "backup", "budget", "budget set", "budget list", "category",
        "category add", "category list", "category remove", "recurring",
        "recurring add", "recurring list", "recurring remove", "recurring run",
    ]
    for command in commands:
        code, output = run([*command.split(), "-help"])
        check(f"-help: {command or '(전체)'}", code == 0 and "usage:" in output, output)


def check_imports() -> None:
    allowed = sys.stdlib_module_names | {"budget_app"}
    external: set[str] = set()
    for path in (ROOT / "budget_app").glob("*.py"):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8-sig"))):
            if isinstance(node, ast.Import):
                names = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom):
                names = [node.module or "budget_app"]
            else:
                continue
            external |= {n.split(".")[0] for n in names} - allowed
    check("표준 라이브러리만 사용", not external, f"외부 import: {external}")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as temp_dir:
        scenario(Path(temp_dir))
    check_help()
    check_imports()
    print(f"\n실패 {len(failures)}건" if failures else "\n모든 점검을 통과했습니다.")
    raise SystemExit(1 if failures else 0)
