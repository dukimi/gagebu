import io
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from dataclasses import replace
from pathlib import Path

from budget_app.cli import main
from budget_app.models import Transaction
from budget_app.repositories import TransactionRepository, initialize

FIRST = Transaction("TX-000001", "expense", "2024-01-05", 150000, "rent",
                    "월세", ["fixed"])
SECOND = Transaction("TX-000002", "expense", "2024-01-15", 45000, "food",
                     "점심", ["meal"])


class UpdateDeleteTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.data_dir = Path(temp.name) / "data"
        initialize(self.data_dir)
        self.repository = TransactionRepository(self.data_dir)
        self.repository.append(FIRST)
        self.repository.append(SECOND)

    def run_cli(self, *argv):
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            return main([*argv, "-datadir", str(self.data_dir)])

    def saved(self):
        return list(self.repository.iter_all())

    def test_only_given_fields_change(self):
        code = self.run_cli("update", "-id", "TX-000002", "-amount", "15000")
        self.assertEqual(code, 0)
        self.assertEqual(self.saved(), [FIRST, replace(SECOND, amount=15000)])

    def test_empty_value_clears_memo_and_tags(self):
        self.assertEqual(
            self.run_cli("update", "-id", "TX-000002", "-memo=", "-tags="), 0
        )
        self.assertEqual(self.saved()[1], replace(SECOND, memo="", tags=[]))

    def test_delete(self):
        self.assertEqual(self.run_cli("delete", "-id", "TX-000001"), 0)
        self.assertEqual(self.saved(), [SECOND])

    def test_missing_id_keeps_file(self):
        before = self.repository.path.read_bytes()
        self.assertEqual(self.run_cli("delete", "-id", "TX-999999"), 1)
        self.assertEqual(
            self.run_cli("update", "-id", "TX-999999", "-amount", "1"), 1
        )
        self.assertEqual(self.repository.path.read_bytes(), before)

    def test_invalid_input_keeps_file(self):
        before = self.repository.path.read_bytes()
        for argv in (
            ["update", "-id", "TX-000001"],
            ["update", "-id", "TX-000001", "-amount", "-5"],
            ["update", "-id", "TX-000001", "-category", "travel"],
            ["delete"],
        ):
            with self.subTest(argv=argv):
                self.assertEqual(self.run_cli(*argv), 2)
        self.assertEqual(self.repository.path.read_bytes(), before)


if __name__ == "__main__":
    unittest.main()