import io
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

from budget_app.cli import main
from budget_app.repositories import TransactionRepository


class RecurringTest(unittest.TestCase):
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

    def add_rule(self, category="rent"):
        return self.run_cli(
            "recurring", "add",
            inputs=["expense", category, "150000", "31", "월세", "fixed"],
        )

    def run_month(self, month):
        return self.run_cli("recurring", "run", "-month", month)[1]

    def saved(self):
        return list(TransactionRepository(self.data_dir).iter_all())

    def test_end_of_month(self):
        self.assertIn("RC-0001", self.add_rule()[1])
        self.run_month("2024-02")
        self.run_month("2024-04")
        self.assertEqual(
            [t.date for t in self.saved()], ["2024-02-29", "2024-04-30"]
        )

    def test_running_twice_does_not_duplicate(self):
        self.add_rule()
        self.assertIn("생성=1, 건너뜀=0", self.run_month("2024-02"))
        self.assertIn("생성=0, 건너뜀=1", self.run_month("2024-02"))
        self.assertEqual(len(self.saved()), 1)

    def test_category_used_by_rule_is_not_removed(self):
        self.add_rule()
        code, _, err = self.run_cli("category", "remove", "-name", "rent")
        self.assertEqual(code, 1)
        self.assertIn("반복 내역 1건", err)

    def test_remove_keeps_transactions_and_id_is_not_reused(self):
        self.add_rule()
        self.run_month("2024-02")
        self.assertEqual(
            self.run_cli("recurring", "remove", "-id", "RC-0001")[0], 0
        )
        self.assertEqual(len(self.saved()), 1)
        self.assertIn("데이터 없음", self.run_cli("recurring", "list")[1])
        self.assertIn("RC-0002", self.add_rule()[1])

    def test_missing_rule_and_invalid_month(self):
        self.assertEqual(
            self.run_cli("recurring", "remove", "-id", "RC-9999")[0], 1
        )
        self.assertEqual(
            self.run_cli("recurring", "run", "-month", "2024-13")[0], 2
        )


if __name__ == "__main__":
    unittest.main()