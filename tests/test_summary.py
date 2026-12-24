import io
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from budget_app.cli import main
from budget_app.models import Transaction
from budget_app.repositories import BudgetStore, TransactionRepository, initialize


class SummaryTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.data_dir = Path(temp.name) / "data"
        initialize(self.data_dir)
        repository = TransactionRepository(self.data_dir)
        for number, (kind, date, amount, category) in enumerate(
            [
                ("expense", "2024-01-05", 150000, "rent"),
                ("expense", "2024-01-15", 45000, "food"),
                ("income", "2024-01-25", 3000000, "salary"),
                ("expense", "2024-01-28", 20000, "transport"),
                ("expense", "2024-02-01", 999, "food"),
            ],
            start=1,
        ):
            repository.append(
                Transaction(f"TX-{number:06d}", kind, date, amount, category)
            )

    def run_cli(self, *argv):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = main([*argv, "-datadir", str(self.data_dir)])
        return code, out.getvalue(), err.getvalue()

    def set_budget(self, amount):
        return self.run_cli(
            "budget", "set", "-month", "2024-01", "-amount", str(amount)
        )

    def summary(self, month="2024-01"):
        return self.run_cli("summary", "-month", month, "-top", "3")[1]

    def test_totals_top_and_warning(self):
        self.set_budget(200000)
        self.assertEqual(
            self.summary().splitlines(),
            [
                "총 수입: 3,000,000원",
                "총 지출: 215,000원",
                "잔액: 2,785,000원",
                "예산: 200,000원 (사용률 107.5%)",
                "[경고] 예산을 15,000원 초과했습니다.",
                "지출 TOP 3",
                "1) rent 150,000원",
                "2) food 45,000원",
                "3) transport 20,000원",
            ],
        )

    def test_exactly_budget_has_no_warning(self):
        self.set_budget(215000)
        out = self.summary()
        self.assertIn("100.0%", out)
        self.assertNotIn("[경고]", out)

    def test_month_without_data(self):
        self.assertIn("2024-03: 데이터 없음", self.summary("2024-03"))

    def test_budget_is_replaced(self):
        self.set_budget(100)
        self.set_budget(500000)
        budgets = BudgetStore(self.data_dir).load()
        self.assertEqual([(b.month, b.amount) for b in budgets], [("2024-01", 500000)])
        self.assertIn("500,000", self.run_cli("budget", "list")[1])

    def test_invalid_input(self):
        for argv in (
            ["summary"],
            ["summary", "-month", "2024-13"],
            ["summary", "-month", "2024-01", "-top", "0"],
            ["budget", "set", "-month", "2024-01", "-amount", "0"],
        ):
            with self.subTest(argv=argv):
                self.assertEqual(self.run_cli(*argv)[0], 2)


if __name__ == "__main__":
    unittest.main()