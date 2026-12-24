import io
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from budget_app.cli import main
from budget_app.models import Transaction
from budget_app.repositories import TransactionRepository, initialize


class SearchTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.data_dir = Path(temp.name) / "data"
        initialize(self.data_dir)
        repository = TransactionRepository(self.data_dir)
        for item in (
            Transaction("TX-000001", "expense", "2024-01-05", 150000, "rent",
                        "월세", ["fixed"]),
            Transaction("TX-000002", "expense", "2024-01-15", 45000, "food",
                        "점심 Lunch", ["meal", "friend"]),
            Transaction("TX-000003", "income", "2024-01-25", 3000000, "salary",
                        "월급", ["fixed"]),
        ):
            repository.append(item)

    def run_cli(self, *argv):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = main(["search", *argv, "-datadir", str(self.data_dir)])
        return code, out.getvalue(), err.getvalue()

    def assert_found(self, argv, numbers):
        code, out, _ = self.run_cli(*argv)
        self.assertEqual(code, 0)
        found = [int(line[3:9]) for line in out.splitlines() if line.startswith("TX-")]
        self.assertEqual(found, numbers)  # 순서(최신순)까지 확인

    def test_each_condition(self):
        cases = [
            (["-from", "2024-01-15"], [3, 2]),
            (["-to", "2024-01-15"], [2, 1]),
            (["-category", "Food"], [2]),
            (["-type", "income"], [3]),
            (["-q", "lunch"], [2]),
            (["-tag", "fixed"], [3, 1]),
        ]
        for argv, numbers in cases:
            with self.subTest(argv=argv):
                self.assert_found(argv, numbers)

    def test_combined_conditions_and_limit(self):
        self.assert_found(["-tag", "fixed", "-type", "expense"], [1])
        self.assert_found(["-tag", "fixed", "-limit", "1"], [3])

    def test_boundary_dates_are_included(self):
        self.assert_found(["-from", "2024-01-05", "-to", "2024-01-25"], [3, 2, 1])

    def test_no_result(self):
        code, out, _ = self.run_cli("-q", "없는말")
        self.assertEqual(code, 0)
        self.assertIn("데이터 없음", out)

    def test_invalid_input(self):
        for argv in (
            [],
            ["-limit", "3"],
            ["-from", "2024-02-01", "-to", "2024-01-01"],
            ["-category", "travel"],
            ["-q", ""],
        ):
            with self.subTest(argv=argv):
                self.assertEqual(self.run_cli(*argv)[0], 2)


if __name__ == "__main__":
    unittest.main()