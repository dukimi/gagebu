import io
import json
import tempfile
import tracemalloc
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

from budget_app.cli import main
from budget_app.formatter import display_width, format_table, truncate
from budget_app.repositories import TransactionRepository
from budget_app.services import BudgetService


class TransactionCommandTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.data_dir = Path(temp.name) / "data"

    def run_cli(self, *argv, inputs=()):
        out, err = io.StringIO(), io.StringIO()
        with mock.patch("builtins.input", side_effect=inputs):
            with redirect_stdout(out), redirect_stderr(err):
                code = main([*argv, "-datadir", str(self.data_dir)])
        return code, out.getvalue(), err.getvalue()

    def add(self, date, memo=""):
        return self.run_cli("add", inputs=[date, "expense", "food", "1000", memo, ""])

    def saved(self):
        return list(TransactionRepository(self.data_dir).iter_all())

    def test_only_wrong_item_is_asked_again(self):
        inputs = ["2024-13-40", "2024-01-15", "expense", "abc", "food",
                  "0", "45000", "점심", "meal,friend"]
        code, out, err = self.run_cli("add", inputs=inputs)
        self.assertEqual(code, 0)
        self.assertEqual(err.count("[오류]"), 3)
        self.assertIn("id=TX-000001", out)
        self.assertEqual(self.saved()[0].tags, ["meal", "friend"])

    def test_cancel_saves_nothing(self):
        code, _, _ = self.run_cli("add", inputs=["2024-01-15", KeyboardInterrupt])
        self.assertEqual(code, 130)
        self.assertEqual(self.saved(), [])

    def test_list_newest_first_with_limit(self):
        for date in ("2024-01-20", "2024-01-25", "2024-01-05"):
            self.add(date)
        out = self.run_cli("list", "-limit", "2")[1]
        self.assertLess(out.index("2024-01-25"), out.index("2024-01-20"))
        self.assertNotIn("2024-01-05", out)

    def test_empty_list_and_invalid_limit(self):
        self.assertIn("데이터 없음", self.run_cli("list")[1])
        self.assertEqual(self.run_cli("list", "-limit", "0")[0], 2)


class FormatterTest(unittest.TestCase):
    def test_korean_columns_are_aligned(self):
        table = format_table(["메모", "금액"], [["점심", "1"], ["lunch", "20"]], {1})
        lines = [line for line in table.splitlines() if "|" in line]
        self.assertEqual(
            len({display_width(line.split("|")[0]) for line in lines}), 1
        )

    def test_truncate(self):
        self.assertTrue(truncate("가" * 20, 30).endswith("..."))
        self.assertLessEqual(display_width(truncate("가" * 20, 30)), 30)


class MemoryTest(unittest.TestCase):
    def peak_of_latest(self, count):
        with tempfile.TemporaryDirectory() as temp:
            data_dir = Path(temp)
            with (data_dir / "transactions.jsonl").open("w", encoding="utf-8") as f:
                for i in range(1, count + 1):
                    record = {"id": f"TX-{i:06d}", "type": "expense",
                              "date": "2024-01-15", "amount": i, "category": "food"}
                    f.write(json.dumps(record) + "\n")
            service = BudgetService(data_dir)
            tracemalloc.start()
            service.latest(10)
            peak = tracemalloc.get_traced_memory()[1]
            tracemalloc.stop()
            return peak

    def test_memory_does_not_grow_with_file_size(self):
        self.peak_of_latest(10)  # 첫 실행의 캐시 생성 비용 제외
        small = self.peak_of_latest(1_000)
        large = self.peak_of_latest(100_000)
        print(f"\n1천 건 {small // 1024}KB, 10만 건 {large // 1024}KB")
        self.assertLess(large, small * 2)


if __name__ == "__main__":
    unittest.main()