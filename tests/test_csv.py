import io
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from dataclasses import replace
from pathlib import Path

from budget_app.cli import main
from budget_app.models import Transaction
from budget_app.repositories import TransactionRepository, initialize

SAMPLE = """date,type,category,amount,memo,tags
2024-01-05,expense,rent,150000,월세,fixed
2024-01-15,expense,food,45000,"점심, 커피","meal,friend"
2024-02-30,expense,food,10000,잘못된 날짜,
"""


class CsvTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.data_dir = self.root / "data"

    def run_cli(self, *argv, data_dir=None):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = main([*argv, "-datadir", str(data_dir or self.data_dir)])
        return code, out.getvalue(), err.getvalue()

    def write(self, text, encoding="utf-8"):
        path = self.root / "import.csv"
        path.write_text(text, encoding=encoding)
        return str(path)

    def saved(self, data_dir=None):
        return list(TransactionRepository(data_dir or self.data_dir).iter_all())

    def test_import_skips_bad_rows(self):
        code, out, _ = self.run_cli("import", "-from", self.write(SAMPLE))
        self.assertEqual(code, 0)
        self.assertIn("4행: 날짜 형식", out)
        self.assertIn("imported=2, skipped=1", out)
        self.assertEqual(self.saved()[1].memo, "점심, 커피")
        self.assertEqual(self.saved()[1].tags, ["meal", "friend"])

    def test_export_then_import_keeps_content(self):
        self.run_cli("import", "-from", self.write(SAMPLE, "utf-8-sig"))
        out_file = str(self.root / "export.csv")
        code, out, _ = self.run_cli("export", "-out", out_file, "-month", "2024-01")
        self.assertEqual(code, 0)
        self.assertIn("2 records", out)
        other = self.root / "other"
        self.assertEqual(
            self.run_cli("import", "-from", out_file, data_dir=other)[0], 0
        )
        without_id = [replace(t, id="") for t in self.saved()]
        self.assertEqual([replace(t, id="") for t in self.saved(other)], without_id)

    def test_export_period_and_month(self):
        self.run_cli("import", "-from", self.write(SAMPLE))
        code, out, _ = self.run_cli(
            "export", "-out", str(self.root / "a.csv"),
            "-from", "2024-01-15", "-to", "2024-01-31",
        )
        self.assertEqual(code, 0)
        self.assertIn("1 records", out)

    def test_missing_column_saves_nothing(self):
        code, _, err = self.run_cli(
            "import", "-from", self.write("date,type\n2024-01-01,expense\n")
        )
        self.assertEqual(code, 1)
        self.assertIn("category, amount", err)
        self.assertEqual(self.saved(), [])

    def test_all_rows_rejected_and_wrong_encoding(self):
        bad = "date,type,category,amount\nx,expense,food,1\n"
        self.assertEqual(self.run_cli("import", "-from", self.write(bad))[0], 1)
        path = self.write(SAMPLE, "cp949")
        self.assertEqual(self.run_cli("import", "-from", path)[0], 1)
        self.assertEqual(self.saved(), [])

    def test_export_needs_period(self):
        out_file = str(self.root / "a.csv")
        for extra in ([], ["-from", "2024-01-01"]):
            with self.subTest(extra=extra):
                self.assertEqual(
                    self.run_cli("export", "-out", out_file, *extra)[0], 2
                )

    def test_export_cannot_overwrite_data_file(self):
        initialize(self.data_dir)
        repository = TransactionRepository(self.data_dir)
        repository.append(
            Transaction("TX-000001", "expense", "2024-01-05", 1, "food")
        )
        before = repository.path.read_bytes()
        code = self.run_cli(
            "export", "-out", str(repository.path), "-month", "2024-01"
        )[0]
        self.assertEqual(code, 1)
        self.assertEqual(repository.path.read_bytes(), before)


if __name__ == "__main__":
    unittest.main()