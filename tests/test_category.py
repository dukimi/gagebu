import io
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

from budget_app.cli import main
from budget_app.models import Transaction
from budget_app.repositories import TransactionRepository


class CategoryCommandTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.data_dir = Path(temp.name) / "data"

    def run_cli(self, *argv):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = main([*argv, "-datadir", str(self.data_dir)])
        return code, out.getvalue(), err.getvalue()

    def test_added_category_remains(self):
        self.assertEqual(self.run_cli("category", "add", "-name", "travel")[0], 0)
        self.assertIn("- travel", self.run_cli("category", "list")[1])

    def test_duplicate_ignores_case(self):
        code, _, err = self.run_cli("category", "add", "-name", "Food")
        self.assertEqual(code, 1)
        self.assertIn("이미 있는", err)

    def test_used_category_is_not_removed(self):
        self.run_cli("category", "list")
        TransactionRepository(self.data_dir).append(
            Transaction("TX-000001", "expense", "2024-01-15", 1000, "food")
        )
        code, _, err = self.run_cli("category", "remove", "-name", "food")
        self.assertEqual(code, 1)
        self.assertIn("거래 1건", err)
        self.assertIn("- food", self.run_cli("category", "list")[1])

    def test_remove(self):
        self.assertEqual(self.run_cli("category", "remove", "-name", "etc")[0], 0)
        self.assertNotIn("- etc", self.run_cli("category", "list")[1])
        self.assertEqual(self.run_cli("category", "remove", "-name", "etc")[0], 1)

    def test_invalid_option_value(self):
        self.assertEqual(self.run_cli("category", "add", "-name", "a,b")[0], 2)

    def test_interactive_input_retries(self):
        with mock.patch("builtins.input", side_effect=["", "travel"]):
            code, out, err = self.run_cli("category", "add")
        self.assertEqual(code, 0)
        self.assertIn("[오류]", err)
        self.assertIn("category=travel", out)


if __name__ == "__main__":
    unittest.main()